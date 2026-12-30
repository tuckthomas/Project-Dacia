mod linked;

use dacia_jobs::{Lease, Supported};
use serde_json::Value;
use sqlx::{
    postgres::{PgConnectOptions, PgPoolOptions},
    ConnectOptions, PgPool,
};
use std::{
    env,
    future::Future,
    io::{self, BufWriter, Write},
    path::Path,
    pin::Pin,
    process::{ExitCode, Stdio},
    time::Duration,
};
use tokio::{
    io::AsyncReadExt,
    process::Command,
    time::{interval_at, sleep, timeout, Instant, MissedTickBehavior},
};

const FAMILIES: [&str; 3] = ["wallachia", "transylvania", "olt"];
const MENDELIAN: &str = "mendelian";
const LINKED: &str = "alphapeel-linked";
const LEASE_SECONDS: i32 = 10;
const HEARTBEAT: Duration = Duration::from_secs(3);
const CAPABILITY_HEARTBEAT: Duration = Duration::from_secs(15);
const DB_TIMEOUT: Duration = Duration::from_secs(2);
const LINKED_PREFLIGHT_TIMEOUT: Duration = Duration::from_secs(20);
const MENDELIAN_TIMEOUT: Duration = Duration::from_secs(45);
const LINKED_TIMEOUT: Duration = Duration::from_secs(10 * 60);
const IDLE_DELAY: Duration = Duration::from_millis(350);
const DB_RETRY_DELAY: Duration = Duration::from_secs(2);
const MAX_OUTPUT_BYTES: u64 = dacia_jobs::MAX_RESULT_BYTES as u64;

fn main() -> ExitCode {
    let args: Vec<_> = env::args().skip(1).collect();
    if let [flag, family] = args.as_slice() {
        if flag == "--compute" {
            return if compute(family).is_ok() {
                ExitCode::SUCCESS
            } else {
                ExitCode::FAILURE
            };
        }
    }
    if !args.is_empty() {
        eprintln!("Project Dacia worker does not accept startup arguments");
        return ExitCode::FAILURE;
    }
    if let Err(message) = supervise() {
        eprintln!("Project Dacia worker: {message}");
        return ExitCode::FAILURE;
    }
    ExitCode::SUCCESS
}

fn compute(family: &str) -> Result<(), ()> {
    let result = dacia_reconstruction::reconstruct(family).map_err(|_| ())?;
    let mut writer = BufWriter::new(io::stdout().lock());
    serde_json::to_writer(&mut writer, &result).map_err(|_| ())?;
    writer.flush().map_err(|_| ())
}

fn mendelian_version(family: &str) -> Option<String> {
    dacia_reconstruction::input_version(family)
        .map(|hash| format!("{}:{hash}", dacia_reconstruction::METHOD))
}

#[tokio::main]
async fn supervise() -> Result<(), &'static str> {
    let database_url = env::var("DATABASE_URL").map_err(|_| "DATABASE_URL is required")?;
    let options = database_url
        .parse::<PgConnectOptions>()
        .map_err(|_| "DATABASE_URL must be a valid PostgreSQL URL")?
        .disable_statement_logging();
    let pool = PgPoolOptions::new()
        .max_connections(2)
        .acquire_timeout(DB_TIMEOUT)
        .connect_lazy_with(options);
    let executable = env::current_exe().map_err(|_| "could not identify the worker executable")?;
    let shutdown = shutdown_signal();
    tokio::pin!(shutdown);
    let linked = tokio::select! {
        biased;
        _ = &mut shutdown => return Ok(()),
        runner = linked_if_ready() => runner,
    };
    let versions = FAMILIES.map(mendelian_version);
    let mut supported: Vec<_> = FAMILIES
        .iter()
        .zip(&versions)
        .filter_map(|(family, version)| {
            version.as_ref().map(|version| Supported {
                dataset: family,
                method: MENDELIAN,
                version,
            })
        })
        .collect();
    if let Some(runner) = linked.as_ref() {
        supported.push(Supported {
            dataset: "olt",
            method: LINKED,
            version: runner.version(),
        });
    }
    let capability_heartbeat = linked
        .as_ref()
        .map(|runner| tokio::spawn(advertise_linked(pool.clone(), runner.version().to_owned())));

    println!("Project Dacia worker started for built-in synthetic reconstructions");
    let mut database_unavailable = false;
    loop {
        let claimed = tokio::select! {
            biased;
            _ = &mut shutdown => break,
            claimed = db(dacia_jobs::claim(&pool, LEASE_SECONDS, &supported)) => claimed,
        };
        let delay = match claimed {
            Ok(lease) => {
                if database_unavailable {
                    println!("Project Dacia worker reconnected to the reconstruction queue");
                    database_unavailable = false;
                }
                if let Some(lease) = lease {
                    let computation = run_job(&executable, &lease, linked.as_ref());
                    let outcome = watch_job(&pool, &lease, computation, shutdown.as_mut()).await;
                    if finish_job(&pool, &lease, outcome).await {
                        break;
                    }
                    continue;
                }
                IDLE_DELAY
            }
            Err(()) => {
                if !database_unavailable {
                    eprintln!(
                        "Project Dacia worker: reconstruction queue is unavailable; retrying"
                    );
                    database_unavailable = true;
                }
                DB_RETRY_DELAY
            }
        };
        tokio::select! {
            biased;
            _ = &mut shutdown => break,
            _ = sleep(delay) => {},
        }
    }
    if let Some(task) = capability_heartbeat {
        task.abort();
        let _ = task.await;
    }
    Ok(())
}

async fn linked_if_ready() -> Option<linked::Runner> {
    let runner = match linked::Runner::from_env() {
        Ok(candidate) => candidate?,
        Err(_) => {
            eprintln!("Project Dacia worker: invalid linked adapter configuration");
            return None;
        }
    };
    if matches!(
        timeout(LINKED_PREFLIGHT_TIMEOUT, runner.preflight()).await,
        Ok(Ok(()))
    ) {
        Some(runner)
    } else {
        eprintln!("Project Dacia worker: linked adapter installation did not pass preflight");
        None
    }
}

async fn advertise_linked(pool: PgPool, version: String) {
    let mut heartbeat = tokio::time::interval(CAPABILITY_HEARTBEAT);
    heartbeat.set_missed_tick_behavior(MissedTickBehavior::Skip);
    let mut unavailable = false;
    loop {
        heartbeat.tick().await;
        let failed = db(dacia_jobs::heartbeat_linked(&pool, &version))
            .await
            .is_err();
        if failed && !unavailable {
            eprintln!("Project Dacia worker: could not refresh linked capability; retrying");
        }
        unavailable = failed;
    }
}

async fn run_job(
    executable: &Path,
    lease: &Lease,
    linked: Option<&linked::Runner>,
) -> Result<Value, ()> {
    let job = &lease.job;
    match job.method.as_str() {
        MENDELIAN if mendelian_version(&job.dataset).as_deref() == Some(job.version.as_str()) => {
            run_mendelian(executable, &job.dataset).await
        }
        LINKED if job.dataset == "olt" => {
            let runner = linked
                .filter(|runner| runner.version() == job.version)
                .ok_or(())?;
            runner.run().await.map_err(|_| ())
        }
        _ => Err(()),
    }
}

async fn run_mendelian(executable: &Path, family: &str) -> Result<Value, ()> {
    // The executable and arguments come from this binary and its embedded family list.
    // Dropping the computation on cancellation, timeout or shutdown kills the child.
    let mut command = Command::new(executable);
    command
        .args(["--compute", family])
        .env_clear()
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .kill_on_drop(true);
    #[cfg(windows)]
    if let Some(root) = env::var_os("SystemRoot") {
        command.env("SystemRoot", root);
    }
    let mut child = command.spawn().map_err(|_| ())?;
    let mut bytes = Vec::new();
    child
        .stdout
        .take()
        .ok_or(())?
        .take(MAX_OUTPUT_BYTES + 1)
        .read_to_end(&mut bytes)
        .await
        .map_err(|_| ())?;
    if bytes.len() as u64 > MAX_OUTPUT_BYTES || !child.wait().await.map_err(|_| ())?.success() {
        return Err(());
    }
    serde_json::from_slice(&bytes).map_err(|_| ())
}

enum Outcome {
    Completed(Value),
    Retry,
    LeaseLost,
    Shutdown,
}

async fn watch_job(
    pool: &PgPool,
    lease: &Lease,
    computation: impl Future<Output = Result<Value, ()>>,
    mut shutdown: Pin<&mut impl Future<Output = ()>>,
) -> Outcome {
    let duration = if lease.job.method == LINKED {
        LINKED_TIMEOUT
    } else {
        MENDELIAN_TIMEOUT
    };
    let deadline = sleep(duration);
    tokio::pin!(computation, deadline);
    let mut heartbeat = interval_at(Instant::now() + HEARTBEAT, HEARTBEAT);
    heartbeat.set_missed_tick_behavior(MissedTickBehavior::Skip);
    loop {
        tokio::select! {
            biased;
            _ = &mut shutdown => return Outcome::Shutdown,
            _ = &mut deadline => return Outcome::Retry,
            _ = heartbeat.tick() => {
                match db(dacia_jobs::renew(pool, lease, LEASE_SECONDS)).await {
                    Ok(true) => {},
                    Ok(false) => return Outcome::LeaseLost,
                    Err(()) => return Outcome::Retry,
                }
            }
            result = &mut computation => return match result {
                Ok(value) => Outcome::Completed(value),
                Err(()) => Outcome::Retry,
            },
        }
    }
}

// Returns true when the supervisor should stop claiming jobs.
async fn finish_job(pool: &PgPool, lease: &Lease, outcome: Outcome) -> bool {
    match outcome {
        Outcome::Completed(value) => {
            if db(dacia_jobs::publish(pool, lease, &value)).await.is_err() {
                retry_job(pool, lease).await;
            }
            false
        }
        Outcome::Retry => {
            retry_job(pool, lease).await;
            false
        }
        Outcome::LeaseLost => false,
        Outcome::Shutdown => {
            retry_job(pool, lease).await;
            true
        }
    }
}

async fn retry_job(pool: &PgPool, lease: &Lease) {
    if db(dacia_jobs::fail(pool, lease)).await.is_err() {
        eprintln!(
            "Project Dacia worker: could not release job {}; its lease will expire",
            lease.job.id
        );
    }
}

async fn db<T>(query: impl Future<Output = Result<T, dacia_jobs::Error>>) -> Result<T, ()> {
    timeout(DB_TIMEOUT, query)
        .await
        .map_err(|_| ())?
        .map_err(|_| ())
}

async fn shutdown_signal() {
    #[cfg(unix)]
    if let Ok(mut terminate) =
        tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate())
    {
        tokio::select! {
            _ = terminate.recv() => {},
            _ = tokio::signal::ctrl_c() => {},
        }
        return;
    }
    let _ = tokio::signal::ctrl_c().await;
}

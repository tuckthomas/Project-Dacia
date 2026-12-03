//! PostgreSQL queue for reconstructions of the built-in synthetic families.
use serde::Serialize;
use serde_json::Value;
use sqlx::{PgPool, Postgres, Transaction};
use std::{error, fmt};

pub const ACTIVE_LIMIT: i64 = 32;
pub const MAX_ATTEMPTS: i32 = 3;
pub const MAX_RESULT_BYTES: usize = 4 * 1024 * 1024;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, sqlx::FromRow)]
pub struct Job {
    pub id: i64,
    pub dataset: String,
    pub method: String,
    pub version: String,
    pub status: String,
    pub attempts: i32,
    pub created_at: String,
    pub updated_at: String,
    pub summary: Option<Value>,
}

#[derive(Debug, Clone)]
pub struct Supported<'a> {
    pub dataset: &'a str,
    pub method: &'a str,
    pub version: &'a str,
}

#[derive(Debug, Clone)]
pub struct Lease {
    pub job: Job,
    pub token: i64,
}

#[derive(Debug)]
pub enum Error {
    InvalidInput,
    Full,
    Unavailable,
    Database(sqlx::Error),
}

impl From<sqlx::Error> for Error {
    fn from(error: sqlx::Error) -> Self {
        Self::Database(error)
    }
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::InvalidInput => "invalid reconstruction job parameters",
            Self::Full => "the reconstruction queue is full",
            Self::Unavailable => "no compatible linked worker is online",
            Self::Database(_) => "reconstruction database operation failed",
        })
    }
}

impl error::Error for Error {
    fn source(&self) -> Option<&(dyn error::Error + 'static)> {
        match self {
            Self::Database(e) => Some(e),
            _ => None,
        }
    }
}

// A waiting admission must count rows committed by the previous lock holder.
const BEGIN: &str = "BEGIN ISOLATION LEVEL READ COMMITTED";
const FIELDS: &str = "id, dataset, method, version, status, attempts,
    to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.US\"Z\"') AS created_at,
    to_char(updated_at AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS.US\"Z\"') AS updated_at,
    result -> 'summary' AS summary";

const ONLINE_PIN: &str = "SELECT EXISTS(SELECT 1 FROM dacia_demo.linked_olt_capability
    WHERE version=$1 AND expires_at > statement_timestamp())";

fn valid_linked_version(version: &str) -> bool {
    version.strip_prefix("olt-linked-v1:").is_some_and(|hash| {
        hash.len() == 64
            && hash
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    })
}

/// Refresh after validating the installed adapter. Heartbeats from an older
/// statement that waited behind another worker must never shorten its window.
pub async fn heartbeat_linked(pool: &PgPool, version: &str) -> Result<(), Error> {
    if !valid_linked_version(version) {
        return Err(Error::InvalidInput);
    }
    sqlx::query("INSERT INTO dacia_demo.linked_olt_capability AS cap (version,expires_at)
        VALUES ($1, statement_timestamp() + interval '60 seconds')
        ON CONFLICT (version) DO UPDATE SET expires_at=GREATEST(cap.expires_at,EXCLUDED.expires_at)")
        .bind(version).execute(pool).await?;
    Ok(())
}

pub async fn supported_online(pool: &PgPool, version: &str) -> Result<bool, Error> {
    if !valid_linked_version(version) {
        return Err(Error::InvalidInput);
    }
    Ok(sqlx::query_scalar(ONLINE_PIN)
        .bind(version)
        .fetch_one(pool)
        .await?)
}

pub async fn enqueue(
    pool: &PgPool,
    dataset: &str,
    method: &str,
    version: &str,
) -> Result<Job, Error> {
    if !matches!(dataset, "wallachia" | "transylvania" | "olt")
        || !(method == "mendelian" || (dataset == "olt" && method == "alphapeel-linked"))
        || (method == "alphapeel-linked" && !valid_linked_version(version))
        || version.is_empty()
        || version.len() > 160
        || !version
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"._:-".contains(&c))
    {
        return Err(Error::InvalidInput);
    }
    let mut tx = pool.begin_with(BEGIN).await?;
    // Only admissions need this lock. Workers can progress while it is held.
    sqlx::query("SELECT pg_advisory_xact_lock(1145127745, 8)")
        .execute(&mut *tx)
        .await?;
    // A cancellation or publication already owning this row wins first. Under
    // READ COMMITTED the locked lookup then rechecks whether the job is active.
    let existing = format!(
        "SELECT {FIELDS} FROM dacia_demo.reconstruction_job
        WHERE dataset=$1 AND method=$2 AND version=$3 AND status IN ('queued','running') FOR UPDATE"
    );
    let active_job = sqlx::query_as::<_, Job>(&existing)
        .bind(dataset)
        .bind(method)
        .bind(version)
        .fetch_optional(&mut *tx)
        .await?;
    if method == "alphapeel-linked"
        && !sqlx::query_scalar::<_, bool>(ONLINE_PIN)
            .bind(version)
            .fetch_one(&mut *tx)
            .await?
    {
        return Err(Error::Unavailable);
    }
    if let Some(job) = active_job {
        tx.commit().await?;
        return Ok(job);
    }
    let active: i64 = sqlx::query_scalar(
        "SELECT count(*) FROM dacia_demo.reconstruction_job
        WHERE status IN ('queued','running')",
    )
    .fetch_one(&mut *tx)
    .await?;
    if active >= ACTIVE_LIMIT {
        return Err(Error::Full);
    }
    let insert = format!(
        "INSERT INTO dacia_demo.reconstruction_job (dataset,method,version)
        SELECT $1,$2,$3 WHERE $2 <> 'alphapeel-linked' OR EXISTS
        (SELECT 1 FROM dacia_demo.linked_olt_capability WHERE version=$3 AND expires_at>statement_timestamp())
        RETURNING {FIELDS}"
    );
    let job = sqlx::query_as::<_, Job>(&insert)
        .bind(dataset)
        .bind(method)
        .bind(version)
        .fetch_optional(&mut *tx)
        .await?
        .ok_or(Error::Unavailable)?;
    tx.commit().await?;
    Ok(job)
}

pub async fn get(pool: &PgPool, id: i64) -> Result<Option<Job>, Error> {
    let sql = format!("SELECT {FIELDS} FROM dacia_demo.reconstruction_job WHERE id=$1");
    Ok(sqlx::query_as(&sql).bind(id).fetch_optional(pool).await?)
}

/// The most recent 50 submissions, newest first. Result payloads are read separately.
pub async fn list(pool: &PgPool) -> Result<Vec<Job>, Error> {
    let sql =
        format!("SELECT {FIELDS} FROM dacia_demo.reconstruction_job ORDER BY id DESC LIMIT 50");
    Ok(sqlx::query_as(&sql).fetch_all(pool).await?)
}

pub async fn result(pool: &PgPool, id: i64) -> Result<Option<Value>, Error> {
    Ok(sqlx::query_scalar(
        "SELECT result FROM dacia_demo.reconstruction_job WHERE id=$1 AND status='succeeded'",
    )
    .bind(id)
    .fetch_optional(pool)
    .await?)
}

fn validate_duration(lease_seconds: i32) -> Result<(), Error> {
    if (1..=3600).contains(&lease_seconds) {
        Ok(())
    } else {
        Err(Error::InvalidInput)
    }
}

/// Claim the oldest available job. An expired last attempt becomes terminal even
/// when the worker died before reporting failure.
pub async fn claim(
    pool: &PgPool,
    lease_seconds: i32,
    supported: &[Supported<'_>],
) -> Result<Option<Lease>, Error> {
    validate_duration(lease_seconds)?;
    let datasets: Vec<_> = supported.iter().map(|s| s.dataset).collect();
    let methods: Vec<_> = supported.iter().map(|s| s.method).collect();
    let versions: Vec<_> = supported.iter().map(|s| s.version).collect();
    let mut tx = pool.begin_with(BEGIN).await?;
    sqlx::query(
        "UPDATE dacia_demo.reconstruction_job SET status='failed',
        lease_until=NULL, updated_at=statement_timestamp() WHERE id IN
        (SELECT id FROM dacia_demo.reconstruction_job WHERE status='running' AND attempts=$1
        AND lease_until <= statement_timestamp() ORDER BY id LIMIT $2 FOR UPDATE SKIP LOCKED)",
    )
    .bind(MAX_ATTEMPTS)
    .bind(ACTIVE_LIMIT)
    .execute(&mut *tx)
    .await?;
    let sql = format!("UPDATE dacia_demo.reconstruction_job SET status='running',
        attempts=attempts+1, updated_at=statement_timestamp(),
        lease_until=statement_timestamp()+make_interval(secs => $1::integer)
        WHERE id=(SELECT id FROM dacia_demo.reconstruction_job
        WHERE (status='queued' OR (status='running' AND attempts<$2 AND lease_until<=statement_timestamp()))
        AND (dataset,method,version) IN (SELECT * FROM unnest($3::text[], $4::text[], $5::text[]))
        ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING {FIELDS}");
    let job = sqlx::query_as::<_, Job>(&sql)
        .bind(lease_seconds)
        .bind(MAX_ATTEMPTS)
        .bind(datasets)
        .bind(methods)
        .bind(versions)
        .fetch_optional(&mut *tx)
        .await?;
    tx.commit().await?;
    Ok(job.map(|job| Lease {
        token: i64::from(job.attempts),
        job,
    }))
}

// Lock first so the database evaluates expiry after any wait for a competing
// cancellation, claim or renewal. The same row guards publication and the lease.
async fn own_lease(
    pool: &PgPool,
    lease: &Lease,
) -> Result<Option<Transaction<'static, Postgres>>, Error> {
    let mut tx = pool.begin_with(BEGIN).await?;
    let locked: Option<i64> = sqlx::query_scalar(
        "SELECT id FROM dacia_demo.reconstruction_job
        WHERE id=$1 AND status='running' AND attempts::bigint=$2 FOR UPDATE",
    )
    .bind(lease.job.id)
    .bind(lease.token)
    .fetch_optional(&mut *tx)
    .await?;
    if locked.is_none() {
        return Ok(None);
    }
    Ok(Some(tx))
}

pub async fn renew(pool: &PgPool, lease: &Lease, lease_seconds: i32) -> Result<bool, Error> {
    validate_duration(lease_seconds)?;
    let Some(mut tx) = own_lease(pool, lease).await? else {
        return Ok(false);
    };
    let rows = sqlx::query("UPDATE dacia_demo.reconstruction_job SET
        lease_until=statement_timestamp()+make_interval(secs => $2::integer), updated_at=statement_timestamp()
        WHERE id=$1 AND lease_until>statement_timestamp()").bind(lease.job.id).bind(lease_seconds)
        .execute(&mut *tx).await?.rows_affected();
    tx.commit().await?;
    Ok(rows == 1)
}

pub async fn publish(pool: &PgPool, lease: &Lease, payload: &Value) -> Result<bool, Error> {
    if !payload.is_object()
        || serde_json::to_vec(payload)
            .map_err(|_| Error::InvalidInput)?
            .len()
            > MAX_RESULT_BYTES
    {
        return Err(Error::InvalidInput);
    }
    let Some(mut tx) = own_lease(pool, lease).await? else {
        return Ok(false);
    };
    let rows = sqlx::query("UPDATE dacia_demo.reconstruction_job SET status='succeeded',
        lease_until=NULL, result=$2, updated_at=statement_timestamp() WHERE id=$1 AND lease_until>statement_timestamp()")
        .bind(lease.job.id).bind(payload).execute(&mut *tx).await?.rows_affected();
    tx.commit().await?;
    Ok(rows == 1)
}

pub async fn fail(pool: &PgPool, lease: &Lease) -> Result<bool, Error> {
    let Some(mut tx) = own_lease(pool, lease).await? else {
        return Ok(false);
    };
    let rows = sqlx::query(
        "UPDATE dacia_demo.reconstruction_job SET
        status=CASE WHEN attempts<$2 THEN 'queued' ELSE 'failed' END, lease_until=NULL,
        updated_at=statement_timestamp() WHERE id=$1 AND lease_until>statement_timestamp()",
    )
    .bind(lease.job.id)
    .bind(MAX_ATTEMPTS)
    .execute(&mut *tx)
    .await?
    .rows_affected();
    tx.commit().await?;
    Ok(rows == 1)
}

/// Idempotent cancellation. A previously terminal job is returned as it stands.
pub async fn cancel(pool: &PgPool, id: i64) -> Result<Option<Job>, Error> {
    let mut tx = pool.begin_with(BEGIN).await?;
    let sql = format!("SELECT {FIELDS} FROM dacia_demo.reconstruction_job WHERE id=$1 FOR UPDATE");
    let job = sqlx::query_as::<_, Job>(&sql)
        .bind(id)
        .fetch_optional(&mut *tx)
        .await?;
    let job = match job {
        Some(j) if matches!(j.status.as_str(), "queued" | "running") => {
            let sql = format!(
                "UPDATE dacia_demo.reconstruction_job SET status='cancelled', lease_until=NULL,
                updated_at=statement_timestamp() WHERE id=$1 RETURNING {FIELDS}"
            );
            Some(sqlx::query_as(&sql).bind(id).fetch_one(&mut *tx).await?)
        }
        other => other,
    };
    tx.commit().await?;
    Ok(job)
}

#[cfg(test)]
mod tests;

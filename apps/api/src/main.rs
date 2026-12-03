mod demo;
mod jobs;

use axum::{extract::State, http::StatusCode, routing::get, Json, Router};
use demo::Pedigree;
use serde::Serialize;
use sqlx::{
    postgres::{PgConnectOptions, PgPoolOptions},
    ConnectOptions, PgPool,
};
use std::{env, net::SocketAddr, process::ExitCode, sync::Arc, time::Duration};

struct AppState {
    pool: PgPool,
    fixture: Pedigree,
    linked_olt_version: Option<String>,
}

#[derive(Serialize)]
struct Health {
    service: &'static str,
    status: &'static str,
    mode: &'static str,
}

async fn health() -> Json<Health> {
    Json(health_status("ok"))
}

fn health_status(status: &'static str) -> Health {
    Health {
        service: "project-dacia-api",
        status,
        mode: "synthetic-development",
    }
}

async fn readiness(State(state): State<Arc<AppState>>) -> (StatusCode, Json<Health>) {
    if demo::read_pedigree(&state.pool, &state.fixture)
        .await
        .is_some()
    {
        (StatusCode::OK, Json(health_status("ok")))
    } else {
        (
            StatusCode::SERVICE_UNAVAILABLE,
            Json(health_status("unavailable")),
        )
    }
}

#[derive(Serialize)]
struct ApiError {
    code: &'static str,
    message: &'static str,
}

async fn pedigree(
    State(state): State<Arc<AppState>>,
) -> Result<Json<Pedigree>, (StatusCode, Json<ApiError>)> {
    demo::read_pedigree(&state.pool, &state.fixture)
        .await
        .map(Json)
        .ok_or((
            StatusCode::SERVICE_UNAVAILABLE,
            Json(ApiError {
                code: "demo_pedigree_unavailable",
                message: "The synthetic pedigree is unavailable.",
            }),
        ))
}

fn app(pool: PgPool, fixture: Pedigree, linked_olt_version: Option<String>) -> Router {
    Router::new()
        .route("/healthz", get(health))
        .route("/api/healthz", get(health))
        .route("/readyz", get(readiness))
        .route("/api/readyz", get(readiness))
        .route("/api/v1/demo/pedigree", get(pedigree))
        .merge(jobs::routes())
        .with_state(Arc::new(AppState {
            pool,
            fixture,
            linked_olt_version,
        }))
}

#[tokio::main]
async fn main() -> ExitCode {
    if let Err(message) = run().await {
        eprintln!("Project Dacia development API: {message}");
        return ExitCode::FAILURE;
    }
    ExitCode::SUCCESS
}

async fn run() -> Result<(), &'static str> {
    let bind = match env::var("DACIA_BIND") {
        Ok(bind) => bind,
        Err(env::VarError::NotPresent) => "127.0.0.1:8080".to_owned(),
        Err(env::VarError::NotUnicode(_)) => return Err("DACIA_BIND must be a socket address"),
    };
    let addr: SocketAddr = bind
        .parse()
        .map_err(|_| "DACIA_BIND must be a socket address")?;
    let database_url = env::var("DATABASE_URL").map_err(|_| "DATABASE_URL is required")?;
    let options = database_url
        .parse::<PgConnectOptions>()
        .map_err(|_| "DATABASE_URL must be a valid PostgreSQL URL")?
        .disable_statement_logging();
    let fixture = Pedigree::generated()?;
    let linked_olt_version = jobs::configured_linked_olt_version()?;

    let pool = PgPoolOptions::new()
        .max_connections(5)
        .acquire_timeout(Duration::from_secs(2))
        .connect_with(options)
        .await
        .map_err(|_| "could not connect to PostgreSQL using DATABASE_URL")?;
    tokio::time::timeout(
        Duration::from_secs(30),
        demo::prepare_database(&pool, &fixture),
    )
    .await
    .map_err(|_| "timed out preparing the PostgreSQL demo database")??;

    let listener = tokio::net::TcpListener::bind(addr)
        .await
        .map_err(|_| "could not listen on DACIA_BIND")?;
    println!("Project Dacia development API listening on {addr}");
    axum::serve(listener, app(pool, fixture, linked_olt_version))
        .with_graceful_shutdown(async {
            let _ = tokio::signal::ctrl_c().await;
        })
        .await
        .map_err(|_| "HTTP server stopped with an error")
}

#[cfg(test)]
mod tests {
    use super::*;
    use axum::{
        body::{to_bytes, Body},
        http::{Request, StatusCode},
    };
    use serde_json::Value;
    use tower::ServiceExt;

    async fn closed_pool() -> PgPool {
        let pool = PgPoolOptions::new().connect_lazy_with(PgConnectOptions::new());
        pool.close().await;
        pool
    }

    async fn get_json(app: Router, path: &str) -> (StatusCode, Value) {
        let response = app
            .oneshot(Request::builder().uri(path).body(Body::empty()).unwrap())
            .await
            .unwrap();
        let status = response.status();
        let body = to_bytes(response.into_body(), 256 * 1024).await.unwrap();
        (status, serde_json::from_slice(&body).unwrap())
    }

    #[tokio::test]
    async fn health_is_explicitly_development_only() {
        let router = app(closed_pool().await, Pedigree::generated().unwrap(), None);
        for path in ["/healthz", "/api/healthz"] {
            let (status, json) = get_json(router.clone(), path).await;
            assert_eq!(status, StatusCode::OK);
            assert_eq!(json["status"], "ok");
            assert_eq!(json["mode"], "synthetic-development");
        }
    }

    #[tokio::test]
    async fn database_loss_keeps_liveness_only() {
        let router = app(closed_pool().await, Pedigree::generated().unwrap(), None);
        for path in ["/readyz", "/api/readyz"] {
            let (status, json) = get_json(router.clone(), path).await;
            assert_eq!(status, StatusCode::SERVICE_UNAVAILABLE);
            assert_eq!(json["status"], "unavailable");
        }
        let (status, json) = get_json(router, "/api/v1/demo/pedigree").await;
        assert_eq!(status, StatusCode::SERVICE_UNAVAILABLE);
        assert_eq!(json["code"], "demo_pedigree_unavailable");
    }

    #[tokio::test]
    async fn no_genetic_upload_endpoint_exists() {
        let router = app(closed_pool().await, Pedigree::generated().unwrap(), None);
        for (path, expected) in [
            ("/api/samples", StatusCode::NOT_FOUND),
            ("/api/v1/samples/uploads", StatusCode::NOT_FOUND),
            ("/api/v1/demo/pedigree", StatusCode::METHOD_NOT_ALLOWED),
        ] {
            let response = router
                .clone()
                .oneshot(
                    Request::builder()
                        .method("POST")
                        .uri(path)
                        .body(Body::empty())
                        .unwrap(),
                )
                .await
                .unwrap();
            assert_eq!(response.status(), expected);
        }
    }

    #[sqlx::test(migrations = false)]
    #[ignore = "requires a disposable PostgreSQL server in DATABASE_URL"]
    async fn readiness_and_pedigree_use_persisted_fixture_after_restart(pool: PgPool) {
        let router = app(pool.clone(), Pedigree::generated().unwrap(), None);
        let (status, _) = get_json(router.clone(), "/readyz").await;
        assert_eq!(status, StatusCode::SERVICE_UNAVAILABLE);

        let fixture = Pedigree::generated().unwrap();
        let expected = serde_json::to_value(&fixture).unwrap();
        demo::prepare_database(&pool, &fixture).await.unwrap();
        let (status, json) = get_json(router.clone(), "/api/v1/demo/pedigree").await;
        assert_eq!(status, StatusCode::OK);
        assert_eq!(json, expected);

        let options = pool.connect_options().as_ref().clone();
        pool.close().await;
        let restarted_pool = PgPoolOptions::new().connect_with(options).await.unwrap();
        let restarted = app(restarted_pool.clone(), Pedigree::generated().unwrap(), None);
        let (status, _) = get_json(restarted.clone(), "/readyz").await;
        assert_eq!(status, StatusCode::OK);
        let (status, json) = get_json(restarted.clone(), "/api/v1/demo/pedigree").await;
        assert_eq!(status, StatusCode::OK);
        assert_eq!(json, expected);

        demo::prepare_database(&restarted_pool, &fixture)
            .await
            .unwrap();
        let count: i64 = sqlx::query_scalar("SELECT count(*) FROM dacia_demo.pedigree")
            .fetch_one(&restarted_pool)
            .await
            .unwrap();
        assert_eq!(count, 1);

        sqlx::query(
            "UPDATE dacia_demo.pedigree
             SET fixture = jsonb_set(fixture, '{persons,0,label}', to_jsonb('Altered demo row'::text))",
        )
        .execute(&restarted_pool)
        .await
        .unwrap();
        let (status, _) = get_json(restarted.clone(), "/readyz").await;
        assert_eq!(status, StatusCode::SERVICE_UNAVAILABLE);
        let (status, _) = get_json(restarted, "/api/v1/demo/pedigree").await;
        assert_eq!(status, StatusCode::SERVICE_UNAVAILABLE);
    }
}

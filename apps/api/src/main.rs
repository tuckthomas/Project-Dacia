use axum::{routing::get, Json, Router};
use serde::Serialize;
use std::{error::Error, net::SocketAddr};

#[derive(Serialize)]
struct Health {
    service: &'static str,
    status: &'static str,
    mode: &'static str,
}

async fn health() -> Json<Health> {
    Json(Health {
        service: "project-dacia-api",
        status: "ok",
        mode: "synthetic-development",
    })
}

fn app() -> Router {
    Router::new()
        .route("/healthz", get(health))
        .route("/api/healthz", get(health))
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn Error>> {
    let addr: SocketAddr = std::env::var("DACIA_BIND")
        .unwrap_or_else(|_| "127.0.0.1:8080".to_owned())
        .parse()?;
    let listener = tokio::net::TcpListener::bind(addr).await?;
    println!("Project Dacia development API listening on {addr}");
    axum::serve(listener, app())
        .with_graceful_shutdown(async {
            let _ = tokio::signal::ctrl_c().await;
        })
        .await?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use axum::{
        body::{to_bytes, Body},
        http::{Request, StatusCode},
    };
    use tower::ServiceExt;

    #[tokio::test]
    async fn health_is_explicitly_development_only() {
        let response = app()
            .oneshot(
                Request::builder()
                    .uri("/api/healthz")
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(response.status(), StatusCode::OK);
        let body = to_bytes(response.into_body(), 4096).await.unwrap();
        let json: serde_json::Value = serde_json::from_slice(&body).unwrap();
        assert_eq!(json["status"], "ok");
        assert_eq!(json["mode"], "synthetic-development");
    }

    #[tokio::test]
    async fn no_genetic_upload_endpoint_exists() {
        let response = app()
            .oneshot(
                Request::builder()
                    .method("POST")
                    .uri("/api/samples")
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(response.status(), StatusCode::NOT_FOUND);
    }
}

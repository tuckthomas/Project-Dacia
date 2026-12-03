use super::{ApiError, AppState};
use axum::{
    extract::{rejection::JsonRejection, DefaultBodyLimit, Path, Query, Request, State},
    http::{header, HeaderMap, HeaderValue, StatusCode, Uri},
    middleware::{self, Next},
    response::Response,
    routing::get,
    Json, Router,
};
use dacia_jobs::{Error, Job};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::{env, future::Future, sync::Arc, time::Duration};

const BASE: &str = "/api/v1/reconstructions";
const MENDELIAN: &str = "mendelian";
const LINKED: &str = "alphapeel-linked";
const QUEUE_TIMEOUT: Duration = Duration::from_secs(2);

type Failure = (StatusCode, Json<ApiError>);

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CreateJob {
    family: String,
    #[serde(default = "default_method")]
    method: String,
}

fn default_method() -> String {
    MENDELIAN.to_owned()
}

#[derive(Deserialize)]
struct FamilyQuery {
    family: String,
}

#[derive(Serialize)]
struct Methods {
    methods: Vec<&'static str>,
}

#[derive(Serialize)]
struct JobView {
    id: String,
    family: String,
    method: String,
    version: String,
    status: String,
    attempts: i32,
    created_at: String,
    updated_at: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    summary: Option<Value>,
}

impl From<Job> for JobView {
    fn from(job: Job) -> Self {
        Self {
            id: job.id.to_string(),
            family: job.dataset,
            method: job.method,
            version: job.version,
            status: job.status,
            attempts: job.attempts,
            created_at: job.created_at,
            updated_at: job.updated_at,
            summary: job.summary,
        }
    }
}

#[derive(Serialize)]
struct JobsView {
    jobs: Vec<JobView>,
}

pub(crate) fn routes() -> Router<Arc<AppState>> {
    Router::new()
        .route(
            BASE,
            get(list_jobs)
                .post(create_job)
                .layer(DefaultBodyLimit::max(1024)),
        )
        .route("/api/v1/reconstructions/methods", get(methods))
        .route(
            "/api/v1/reconstructions/{id}",
            get(get_job).delete(cancel_job),
        )
        .route("/api/v1/reconstructions/{id}/result", get(get_result))
        .layer(middleware::from_fn(no_store))
}

async fn no_store(request: Request, next: Next) -> Response {
    let mut response = next.run(request).await;
    response
        .headers_mut()
        .insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
    response
}

pub(crate) fn configured_linked_olt_version() -> Result<Option<String>, &'static str> {
    match env::var("DACIA_LINKED_OLT_SHA256") {
        Ok(hash) if hash.is_empty() => Ok(None),
        Ok(hash)
            if hash.len() == 64
                && hash
                    .bytes()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) =>
        {
            Ok(Some(format!("olt-linked-v1:{hash}")))
        }
        Err(env::VarError::NotPresent) => Ok(None),
        _ => Err("DACIA_LINKED_OLT_SHA256 must be a lowercase SHA-256 hash"),
    }
}

async fn methods(
    State(state): State<Arc<AppState>>,
    query: Result<Query<FamilyQuery>, axum::extract::rejection::QueryRejection>,
) -> Result<Json<Methods>, Failure> {
    let Query(query) = query.map_err(|_| {
        failure(
            StatusCode::BAD_REQUEST,
            "invalid_request",
            "Supply a family query parameter.",
        )
    })?;
    if dacia_reconstruction::input_version(&query.family).is_none() {
        return Err(unknown_family());
    }
    let mut methods = vec![MENDELIAN];
    if let Some(version) = state
        .linked_olt_version
        .as_deref()
        .filter(|_| query.family == "olt")
    {
        if matches!(
            tokio::time::timeout(
                QUEUE_TIMEOUT,
                dacia_jobs::supported_online(&state.pool, version)
            )
            .await,
            Ok(Ok(true))
        ) {
            methods.push(LINKED);
        }
    }
    Ok(Json(Methods { methods }))
}

async fn create_job(
    State(state): State<Arc<AppState>>,
    headers: HeaderMap,
    request: Result<Json<CreateJob>, JsonRejection>,
) -> Result<(StatusCode, [(header::HeaderName, String); 1], Json<JobView>), Failure> {
    check_mutation_origin(&headers)?;
    let Json(request) = request.map_err(json_failure)?;
    let input_hash =
        dacia_reconstruction::input_version(&request.family).ok_or_else(unknown_family)?;
    let version = match request.method.as_str() {
        MENDELIAN => format!("{}:{input_hash}", dacia_reconstruction::METHOD),
        LINKED if request.family == "olt" => state
            .linked_olt_version
            .clone()
            .ok_or_else(method_unavailable)?,
        _ => {
            return Err(failure(
                StatusCode::UNPROCESSABLE_ENTITY,
                "invalid_method",
                "Select a reconstruction method available for this family.",
            ));
        }
    };
    let job = queue(dacia_jobs::enqueue(
        &state.pool,
        &request.family,
        &request.method,
        &version,
    ))
    .await?;
    let location = format!("{BASE}/{}", job.id);
    Ok((
        StatusCode::ACCEPTED,
        [(header::LOCATION, location)],
        Json(job.into()),
    ))
}

async fn list_jobs(State(state): State<Arc<AppState>>) -> Result<Json<JobsView>, Failure> {
    let jobs = queue(dacia_jobs::list(&state.pool)).await?;
    Ok(Json(JobsView {
        jobs: jobs.into_iter().map(JobView::from).collect(),
    }))
}

async fn get_job(
    State(state): State<Arc<AppState>>,
    path: Result<Path<String>, axum::extract::rejection::PathRejection>,
) -> Result<Json<JobView>, Failure> {
    let job = queue(dacia_jobs::get(&state.pool, job_id(path)?))
        .await?
        .ok_or_else(not_found)?;
    Ok(Json(job.into()))
}

async fn cancel_job(
    State(state): State<Arc<AppState>>,
    headers: HeaderMap,
    path: Result<Path<String>, axum::extract::rejection::PathRejection>,
) -> Result<Json<JobView>, Failure> {
    check_mutation_origin(&headers)?;
    let job = queue(dacia_jobs::cancel(&state.pool, job_id(path)?))
        .await?
        .ok_or_else(not_found)?;
    Ok(Json(job.into()))
}

async fn get_result(
    State(state): State<Arc<AppState>>,
    path: Result<Path<String>, axum::extract::rejection::PathRejection>,
) -> Result<Json<Value>, Failure> {
    let id = job_id(path)?;
    let job = queue(dacia_jobs::get(&state.pool, id))
        .await?
        .ok_or_else(not_found)?;
    if job.status != "succeeded" {
        return Err(failure(
            StatusCode::CONFLICT,
            "result_unavailable",
            "Only a succeeded job has a reconstruction result.",
        ));
    }
    let value = queue(dacia_jobs::result(&state.pool, id))
        .await?
        .ok_or_else(unavailable)?;
    Ok(Json(value))
}

fn job_id(
    path: Result<Path<String>, axum::extract::rejection::PathRejection>,
) -> Result<i64, Failure> {
    let Path(value) = path.map_err(|_| not_found())?;
    if !value.bytes().all(|b| b.is_ascii_digit()) {
        return Err(not_found());
    }
    value
        .parse::<i64>()
        .ok()
        .filter(|id| *id > 0)
        .ok_or_else(not_found)
}

fn check_mutation_origin(headers: &HeaderMap) -> Result<(), Failure> {
    let site = headers.get("sec-fetch-site");
    let allowed = match site {
        Some(value) if value == "same-origin" => true,
        Some(value) if value != "none" => false,
        _ => headers.get(header::ORIGIN).is_none_or(|origin| {
            let origin = origin
                .to_str()
                .ok()
                .and_then(|value| value.parse::<Uri>().ok());
            origin.is_some_and(|uri| {
                matches!(uri.scheme_str(), Some("http" | "https"))
                    && uri.path() == "/"
                    && uri.query().is_none()
                    && uri.authority().is_some_and(|origin_host| {
                        headers.get(header::HOST).is_some_and(|host| {
                            origin_host
                                .as_str()
                                .as_bytes()
                                .eq_ignore_ascii_case(host.as_bytes())
                        })
                    })
            })
        }),
    };
    if !allowed {
        return Err(failure(
            StatusCode::FORBIDDEN,
            "cross_origin_request",
            "Submit changes from the same site as Project Dacia.",
        ));
    }
    Ok(())
}

async fn queue<T>(query: impl Future<Output = Result<T, Error>>) -> Result<T, Failure> {
    match tokio::time::timeout(QUEUE_TIMEOUT, query).await {
        Ok(Ok(value)) => Ok(value),
        Ok(Err(Error::Full)) => Err(failure(
            StatusCode::TOO_MANY_REQUESTS,
            "queue_full",
            "The reconstruction queue is full. Try again after another job finishes.",
        )),
        Ok(Err(Error::InvalidInput)) => Err(failure(
            StatusCode::UNPROCESSABLE_ENTITY,
            "invalid_request",
            "The reconstruction request is invalid.",
        )),
        Ok(Err(Error::Unavailable)) => Err(method_unavailable()),
        Ok(Err(Error::Database(_))) | Err(_) => Err(unavailable()),
    }
}

fn json_failure(error: JsonRejection) -> Failure {
    let status = error.status();
    let (code, message) = match status {
        StatusCode::UNSUPPORTED_MEDIA_TYPE => (
            "unsupported_media_type",
            "Use an application/json request body.",
        ),
        StatusCode::UNPROCESSABLE_ENTITY => {
            ("invalid_request", "Supply a family and an optional method.")
        }
        StatusCode::PAYLOAD_TOO_LARGE => {
            ("body_too_large", "The reconstruction request is too large.")
        }
        _ => ("invalid_json", "Supply a valid JSON request body."),
    };
    failure(status, code, message)
}

fn failure(status: StatusCode, code: &'static str, message: &'static str) -> Failure {
    (status, Json(ApiError { code, message }))
}

fn unknown_family() -> Failure {
    failure(
        StatusCode::UNPROCESSABLE_ENTITY,
        "invalid_family",
        "Select a built-in synthetic family.",
    )
}

fn method_unavailable() -> Failure {
    failure(
        StatusCode::UNPROCESSABLE_ENTITY,
        "method_unavailable",
        "The linked method is currently unavailable for this family.",
    )
}

fn not_found() -> Failure {
    failure(
        StatusCode::NOT_FOUND,
        "reconstruction_not_found",
        "The reconstruction job does not exist.",
    )
}

fn unavailable() -> Failure {
    failure(
        StatusCode::SERVICE_UNAVAILABLE,
        "reconstruction_unavailable",
        "The reconstruction queue is unavailable.",
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use axum::body::{to_bytes, Body};
    use serde_json::json;
    use sqlx::postgres::{PgConnectOptions, PgPoolOptions};
    use tower::ServiceExt;

    async fn closed_app(linked_version: Option<String>) -> Router {
        let pool = PgPoolOptions::new().connect_lazy_with(PgConnectOptions::new());
        pool.close().await;
        crate::app(pool, crate::Pedigree::generated().unwrap(), linked_version)
    }

    async fn response(app: Router, request: Request) -> (StatusCode, Value) {
        let response = app.oneshot(request).await.unwrap();
        let status = response.status();
        assert_eq!(response.headers()[header::CACHE_CONTROL], "no-store");
        let body = to_bytes(response.into_body(), 4096).await.unwrap();
        (status, serde_json::from_slice(&body).unwrap())
    }

    #[tokio::test]
    async fn advertises_native_when_no_linked_worker_can_be_checked() {
        let endpoint = "/api/v1/reconstructions/methods?family=";
        for (family, enabled, expected) in [
            ("olt", true, json!(["mendelian"])),
            ("olt", false, json!(["mendelian"])),
            ("wallachia", true, json!(["mendelian"])),
        ] {
            let router =
                closed_app(enabled.then(|| format!("olt-linked-v1:{}", "a".repeat(64)))).await;
            let request = Request::builder()
                .uri(format!("{endpoint}{family}"))
                .body(Body::empty())
                .unwrap();
            let (status, body) = response(router, request).await;
            assert_eq!(status, StatusCode::OK);
            assert_eq!(body["methods"], expected);
        }
    }

    #[sqlx::test(migrations = false)]
    #[ignore = "requires a disposable PostgreSQL server in DATABASE_URL"]
    async fn requires_the_exact_linked_worker_heartbeat_before_admission(pool: sqlx::PgPool) {
        let fixture = crate::Pedigree::generated().unwrap();
        crate::demo::prepare_database(&pool, &fixture)
            .await
            .unwrap();
        let version = format!("olt-linked-v1:{}", "a".repeat(64));
        let other = format!("olt-linked-v1:{}", "b".repeat(64));
        let router = crate::app(pool.clone(), fixture, Some(version.clone()));
        let methods_request = || {
            Request::builder()
                .uri("/api/v1/reconstructions/methods?family=olt")
                .body(Body::empty())
                .unwrap()
        };
        let create_request = || {
            Request::builder()
                .method("POST")
                .uri(BASE)
                .header(header::CONTENT_TYPE, "application/json")
                .body(Body::from(
                    r#"{"family":"olt","method":"alphapeel-linked"}"#,
                ))
                .unwrap()
        };

        dacia_jobs::heartbeat_linked(&pool, &other).await.unwrap();
        let (_, methods) = response(router.clone(), methods_request()).await;
        assert_eq!(methods["methods"], json!(["mendelian"]));
        let (status, failure) = response(router.clone(), create_request()).await;
        assert_eq!(status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(failure["code"], "method_unavailable");

        dacia_jobs::heartbeat_linked(&pool, &version).await.unwrap();
        let (_, methods) = response(router.clone(), methods_request()).await;
        assert_eq!(methods["methods"], json!(["mendelian", "alphapeel-linked"]));
        let (status, job) = response(router, create_request()).await;
        assert_eq!(status, StatusCode::ACCEPTED);
        assert_eq!(job["version"], version);
    }

    #[tokio::test]
    async fn rejects_untrusted_mutations_and_invalid_json_before_queue_access() {
        let router = closed_app(None).await;
        for (content_type, body, status, code) in [
            (
                "text/plain",
                r#"{"family":"olt"}"#,
                StatusCode::UNSUPPORTED_MEDIA_TYPE,
                "unsupported_media_type",
            ),
            (
                "application/json",
                "{",
                StatusCode::BAD_REQUEST,
                "invalid_json",
            ),
            (
                "application/json",
                r#"{"family":"olt","path":"input.txt"}"#,
                StatusCode::UNPROCESSABLE_ENTITY,
                "invalid_request",
            ),
            (
                "application/json",
                r#"{"family":"unknown"}"#,
                StatusCode::UNPROCESSABLE_ENTITY,
                "invalid_family",
            ),
            (
                "application/json",
                r#"{"family":"olt","method":"alphapeel-linked"}"#,
                StatusCode::UNPROCESSABLE_ENTITY,
                "method_unavailable",
            ),
            (
                "application/json",
                r#"{"family":"olt"}"#,
                StatusCode::SERVICE_UNAVAILABLE,
                "reconstruction_unavailable",
            ),
        ] {
            let request = Request::builder()
                .method("POST")
                .uri(BASE)
                .header(header::CONTENT_TYPE, content_type)
                .body(Body::from(body))
                .unwrap();
            let (actual, value) = response(router.clone(), request).await;
            assert_eq!(actual, status);
            assert_eq!(value["code"], code);
        }

        let request = Request::builder()
            .method("DELETE")
            .uri(format!("{BASE}/1"))
            .header("sec-fetch-site", "cross-site")
            .body(Body::empty())
            .unwrap();
        let (status, body) = response(router.clone(), request).await;
        assert_eq!(status, StatusCode::FORBIDDEN);
        assert_eq!(body["code"], "cross_origin_request");

        let request = Request::builder()
            .method("POST")
            .uri(BASE)
            .header(header::CONTENT_TYPE, "application/json")
            .header(header::ORIGIN, "http://localhost:5173")
            .header(header::HOST, "api:8080")
            .header("sec-fetch-site", "same-origin")
            .body(Body::from(r#"{"family":"olt"}"#))
            .unwrap();
        assert_eq!(
            response(router, request).await.0,
            StatusCode::SERVICE_UNAVAILABLE
        );
    }
}

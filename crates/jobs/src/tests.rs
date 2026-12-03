use super::*;
use serde_json::json;

const V: &str = "mendelian-v1:synthetic-example";
const NATIVE: &[Supported<'static>] = &[Supported {
    dataset: "olt",
    method: "mendelian",
    version: V,
}];
const PIN: &str = "olt-linked-v1:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const LINKED: &[Supported<'static>] = &[Supported {
    dataset: "olt",
    method: "alphapeel-linked",
    version: PIN,
}];

async fn insert(pool: &PgPool) -> Job {
    enqueue(pool, "olt", "mendelian", V).await.unwrap()
}

async fn expire(pool: &PgPool, job: i64) {
    sqlx::query(
        "UPDATE dacia_demo.reconstruction_job SET lease_until=clock_timestamp() WHERE id=$1",
    )
    .bind(job)
    .execute(pool)
    .await
    .unwrap();
}

#[sqlx::test(migrations = "../../apps/api/migrations")]
#[ignore = "requires a disposable PostgreSQL server in DATABASE_URL"]
async fn concurrent_admission_dedupes_and_rejects_full_queue(pool: PgPool) {
    let (a, b) = tokio::join!(insert(&pool), insert(&pool));
    assert_eq!(a.id, b.id);
    for i in 1..ACTIVE_LIMIT - 1 {
        enqueue(&pool, "olt", "mendelian", &format!("v{i}"))
            .await
            .unwrap();
    }
    let (first, second) = tokio::join!(
        enqueue(&pool, "olt", "mendelian", "edge-a"),
        enqueue(&pool, "olt", "mendelian", "edge-b")
    );
    assert!(matches!(
        (first, second),
        (Ok(_), Err(Error::Full)) | (Err(Error::Full), Ok(_))
    ));
    assert_eq!(insert(&pool).await.id, a.id);
    assert!(matches!(
        enqueue(&pool, "olt", "mendelian", "overflow").await,
        Err(Error::Full)
    ));
    assert_eq!(list(&pool).await.unwrap().len() as i64, ACTIVE_LIMIT);
    assert!(matches!(
        enqueue(&pool, "human", "mendelian", V).await,
        Err(Error::InvalidInput)
    ));
    assert!(matches!(
        enqueue(&pool, "wallachia", "alphapeel-linked", V).await,
        Err(Error::InvalidInput)
    ));
    assert!(matches!(
        enqueue(&pool, "olt", "mendelian", "").await,
        Err(Error::InvalidInput)
    ));
    assert_eq!(
        cancel(&pool, a.id).await.unwrap().unwrap().status,
        "cancelled"
    );
    assert_ne!(insert(&pool).await.id, a.id);
}

#[sqlx::test(migrations = "../../apps/api/migrations")]
#[ignore = "requires a disposable PostgreSQL server in DATABASE_URL"]
async fn claim_skips_locked_rows_and_unsupported_versions(pool: PgPool) {
    heartbeat_linked(&pool, PIN).await.unwrap();
    let ext = enqueue(&pool, "olt", "alphapeel-linked", PIN)
        .await
        .unwrap();
    let native = insert(&pool).await;
    let legacy = enqueue(&pool, "olt", "mendelian", "previous")
        .await
        .unwrap();
    let other = enqueue(&pool, "wallachia", "mendelian", V).await.unwrap();
    let mut tx = pool.begin().await.unwrap();
    sqlx::query("SELECT id FROM dacia_demo.reconstruction_job WHERE id=$1 FOR UPDATE")
        .bind(native.id)
        .execute(&mut *tx)
        .await
        .unwrap();
    assert!(
        tokio::time::timeout(std::time::Duration::from_secs(2), claim(&pool, 30, NATIVE))
            .await
            .unwrap()
            .unwrap()
            .is_none()
    );
    let linked = claim(&pool, 30, LINKED).await.unwrap().unwrap();
    assert_eq!(linked.job.id, ext.id);
    tx.commit().await.unwrap();
    let (a, b) = tokio::join!(claim(&pool, 30, NATIVE), claim(&pool, 30, NATIVE));
    let got: Vec<_> = [a.unwrap(), b.unwrap()].into_iter().flatten().collect();
    assert_eq!(got.len(), 1);
    assert_eq!(got[0].job.id, native.id);
    assert_eq!(get(&pool, legacy.id).await.unwrap().unwrap().attempts, 0);
    assert_eq!(get(&pool, other.id).await.unwrap().unwrap().attempts, 0);
    assert!(claim(&pool, 30, &[]).await.unwrap().is_none());
}

#[sqlx::test(migrations = "../../apps/api/migrations")]
#[ignore = "requires a disposable PostgreSQL server in DATABASE_URL"]
async fn stale_worker_and_restarted_connection_cannot_replace_published_result(pool: PgPool) {
    let job = insert(&pool).await;
    let first = claim(&pool, 30, NATIVE).await.unwrap().unwrap();
    assert!(renew(&pool, &first, 60).await.unwrap());
    expire(&pool, job.id).await;
    assert!(!publish(&pool, &first, &json!({"summary":{"called":0}}))
        .await
        .unwrap());
    assert!(!renew(&pool, &first, 60).await.unwrap());
    let restarted = PgPool::connect_with((*pool.connect_options()).clone())
        .await
        .unwrap();
    let second = claim(&restarted, 30, NATIVE).await.unwrap().unwrap();
    assert_eq!(second.job.id, job.id);
    assert_eq!(second.token, first.token + 1);
    assert!(!fail(&pool, &first).await.unwrap());
    let result_doc = json!({"summary":{"called":4},"calls":[]});
    assert!(result(&pool, job.id).await.unwrap().is_none());
    assert!(publish(&restarted, &second, &result_doc).await.unwrap());
    assert!(!publish(&pool, &second, &json!({"summary":"replacement"}))
        .await
        .unwrap());
    assert_eq!(
        result(&pool, job.id).await.unwrap(),
        Some(result_doc.clone())
    );
    assert_eq!(
        cancel(&pool, job.id).await.unwrap().unwrap().status,
        "succeeded"
    );
    assert_eq!(
        get(&pool, job.id).await.unwrap().unwrap().summary,
        Some(result_doc["summary"].clone())
    );
    assert_ne!(insert(&pool).await.id, job.id);
    let outcomes: Vec<String> = sqlx::query_scalar(
        "SELECT outcome FROM dacia_demo.reconstruction_attempt WHERE job_id=$1 ORDER BY number",
    )
    .bind(job.id)
    .fetch_all(&pool)
    .await
    .unwrap();
    assert_eq!(outcomes, ["expired", "succeeded"]);
    for sql in [
        "UPDATE dacia_demo.reconstruction_job SET result='{}' WHERE id=$1",
        "UPDATE dacia_demo.reconstruction_job SET version='replacement' WHERE id=$1",
    ] {
        let err = sqlx::query(sql)
            .bind(job.id)
            .execute(&pool)
            .await
            .unwrap_err();
        assert_eq!(
            err.as_database_error().unwrap().code().as_deref(),
            Some("23514")
        );
    }
    restarted.close().await;
}

#[sqlx::test(migrations = "../../apps/api/migrations")]
#[ignore = "requires a disposable PostgreSQL server in DATABASE_URL"]
async fn cancellation_and_retry_budget_survive_worker_death(pool: PgPool) {
    let queued = insert(&pool).await;
    for _ in 0..2 {
        assert_eq!(
            cancel(&pool, queued.id).await.unwrap().unwrap().status,
            "cancelled"
        );
    }
    assert!(claim(&pool, 30, NATIVE).await.unwrap().is_none());
    let running = insert(&pool).await;
    let lease = claim(&pool, 30, NATIVE).await.unwrap().unwrap();
    cancel(&pool, running.id).await.unwrap();
    assert!(!publish(&pool, &lease, &json!({})).await.unwrap());
    assert!(!renew(&pool, &lease, 60).await.unwrap());
    assert!(result(&pool, running.id).await.unwrap().is_none());
    for crash in [false, true] {
        let job = insert(&pool).await;
        for attempt in 1..=MAX_ATTEMPTS {
            let lease = claim(&pool, 30, NATIVE).await.unwrap().unwrap();
            assert_eq!((lease.job.id, lease.job.attempts), (job.id, attempt));
            if crash {
                expire(&pool, job.id).await;
            } else {
                assert!(fail(&pool, &lease).await.unwrap());
            }
        }
        assert!(claim(&pool, 30, &[]).await.unwrap().is_none());
        assert_eq!(get(&pool, job.id).await.unwrap().unwrap().status, "failed");
        assert!(result(&pool, job.id).await.unwrap().is_none());
    }
}

#[sqlx::test(migrations = "../../apps/api/migrations")]
#[ignore = "requires a disposable PostgreSQL server in DATABASE_URL"]
async fn cancellation_and_publication_have_one_durable_winner(pool: PgPool) {
    let job = insert(&pool).await;
    let lease = claim(&pool, 30, NATIVE).await.unwrap().unwrap();
    assert!(matches!(
        publish(&pool, &lease, &json!(4)).await,
        Err(Error::InvalidInput)
    ));
    let payload = json!({"summary":{"total":42}});
    let (published, cancelled) =
        tokio::join!(publish(&pool, &lease, &payload), cancel(&pool, job.id));
    let published = published.unwrap();
    let terminal = cancelled.unwrap().unwrap();
    assert_eq!(
        terminal.status,
        if published { "succeeded" } else { "cancelled" }
    );
    assert_eq!(
        result(&pool, job.id).await.unwrap(),
        published.then_some(payload)
    );
    assert_eq!(get(&pool, job.id).await.unwrap(), Some(terminal));
}

#[sqlx::test(migrations = "../../apps/api/migrations")]
#[ignore = "requires a disposable PostgreSQL server in DATABASE_URL"]
async fn lease_expiry_is_checked_after_waiting_for_a_row_lock(pool: PgPool) {
    let job = insert(&pool).await;
    let lease = claim(&pool, 30, NATIVE).await.unwrap().unwrap();
    let mut lock = pool.begin().await.unwrap();
    sqlx::query("SELECT id FROM dacia_demo.reconstruction_job WHERE id=$1 FOR UPDATE")
        .bind(job.id)
        .execute(&mut *lock)
        .await
        .unwrap();
    let payload = json!({"summary":{}});
    let publish = publish(&pool, &lease, &payload);
    tokio::pin!(publish);
    // Keep the same in-flight publication across the wait and the lock release.
    assert!(
        tokio::time::timeout(std::time::Duration::from_millis(40), &mut publish)
            .await
            .is_err()
    );
    sqlx::query(
        "UPDATE dacia_demo.reconstruction_job SET lease_until=clock_timestamp() WHERE id=$1",
    )
    .bind(job.id)
    .execute(&mut *lock)
    .await
    .unwrap();
    lock.commit().await.unwrap();
    assert!(!publish.await.unwrap());
    assert!(result(&pool, job.id).await.unwrap().is_none());
}

#[sqlx::test(migrations = "../../apps/api/migrations")]
#[ignore = "requires a disposable PostgreSQL server in DATABASE_URL"]
async fn optional_admission_requires_fresh_exact_pin_and_preserves_queued_jobs(pool: PgPool) {
    const OTHER_PIN: &str =
        "olt-linked-v1:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
    assert!(matches!(
        heartbeat_linked(&pool, "invalid").await,
        Err(Error::InvalidInput)
    ));
    assert!(!supported_online(&pool, PIN).await.unwrap());
    heartbeat_linked(&pool, OTHER_PIN).await.unwrap();
    assert!(matches!(
        enqueue(&pool, "olt", "alphapeel-linked", PIN).await,
        Err(Error::Unavailable)
    ));
    heartbeat_linked(&pool, PIN).await.unwrap();
    let waiting = enqueue(&pool, "olt", "alphapeel-linked", PIN)
        .await
        .unwrap();
    assert!(supported_online(&pool, PIN).await.unwrap());
    // A later-finishing heartbeat must preserve a later expiry already recorded by a peer.
    sqlx::query("UPDATE dacia_demo.linked_olt_capability SET expires_at=clock_timestamp()+interval '90 seconds' WHERE version=$1")
        .bind(PIN).execute(&pool).await.unwrap();
    heartbeat_linked(&pool, PIN).await.unwrap();
    let preserved:bool=sqlx::query_scalar("SELECT expires_at > clock_timestamp()+interval '80 seconds' FROM dacia_demo.linked_olt_capability WHERE version=$1")
        .bind(PIN).fetch_one(&pool).await.unwrap();
    assert!(preserved);
    sqlx::query(
        "UPDATE dacia_demo.linked_olt_capability SET expires_at=clock_timestamp() WHERE version=$1",
    )
    .bind(PIN)
    .execute(&pool)
    .await
    .unwrap();
    assert!(!supported_online(&pool, PIN).await.unwrap());
    assert!(matches!(
        enqueue(&pool, "olt", "alphapeel-linked", PIN).await,
        Err(Error::Unavailable)
    ));
    assert_eq!(
        get(&pool, waiting.id).await.unwrap().unwrap().status,
        "queued"
    );
    assert_eq!(insert(&pool).await.status, "queued");
    heartbeat_linked(&pool, PIN).await.unwrap();
    assert_eq!(
        enqueue(&pool, "olt", "alphapeel-linked", PIN)
            .await
            .unwrap()
            .id,
        waiting.id
    );
}

#[sqlx::test(migrations = "../../apps/api/migrations")]
#[ignore = "requires a disposable PostgreSQL server in DATABASE_URL"]
async fn duplicate_submission_waits_for_transaction_already_cancelling_the_job(pool: PgPool) {
    let original = insert(&pool).await;
    let mut cancelling = pool.begin().await.unwrap();
    sqlx::query("UPDATE dacia_demo.reconstruction_job SET status='cancelled', updated_at=clock_timestamp() WHERE id=$1")
        .bind(original.id).execute(&mut *cancelling).await.unwrap();
    let submission = insert(&pool);
    tokio::pin!(submission);
    assert!(
        tokio::time::timeout(std::time::Duration::from_millis(40), &mut submission)
            .await
            .is_err()
    );
    cancelling.commit().await.unwrap();
    let successor = submission.await;
    assert_ne!(successor.id, original.id);
    assert_eq!(successor.status, "queued");
    assert_eq!(
        get(&pool, original.id).await.unwrap().unwrap().status,
        "cancelled"
    );
}

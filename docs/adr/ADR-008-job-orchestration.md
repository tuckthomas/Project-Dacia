# ADR-008 — Durable scheduling and permission-scoped cache

| Status | Proposed on | Decision owner | Independent review requested from | Work packages |
|---|---|---|---|---|
| Proposed | 2026-12-02 | Backend / platform | Security and integration QA | WP-00, WP-03, WP-08, WP-19 |

## Context and options

Jobs span process restarts and permissions can expire during an attempt. The approved reconstruction can precede the newest attempted run.

An in-memory queue loses state on restart. A separate broker adds another recovery boundary. PostgreSQL leases can share a transaction with attempt state and the canonical publication pointer.

## Proposed decision and consequences

Use bounded, transactional claims, lease expiry and fencing tokens for attempts. Stage and verify output, then commit the pointer only for a current authorized lease. Include workspace, effective permissions, exact inputs, resources, adapter, parameters and seed in cache identity.

Retries need idempotency and backpressure. Recheck permissions on dispatch, read, publish and export. Compare and lock the effective authorization generation used by the job within the same database transaction that publishes the canonical pointer. Revocation must advance that generation under the same lock, so publication either precedes revocation and is then restricted, or fails its recheck. Stale tokens cannot publish a successor's data. Long-running jobs expose polling or SSE.

## Migration and rollback

Schema upgrades retain attempt history and manifest versions. A future broker can carry opaque wake-up events while the database guards duplicate publication. Drain or expire old leases before rollback.

## Evidence and open decision

Plan §11 provides job states and failure scenarios. Durable claims, failure recovery and cache invalidation require WP-08 testing.

Platform and QA to test duplicate delivery, worker death, expired lease, revocation mid-run and unchanged approved outputs after failure. Revisit a broker only with measured contention.

[Master plan §§5.3, 11, 19](../plan.md) · [Discovery register](../discovery.md)

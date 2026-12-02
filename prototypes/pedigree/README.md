# Pedigree database prototype

PRO-7 / WP-02.1–.3 and .7, FR-01 / FR-05. This schema is a disposable design for review under plan §18.2. The API, startup and production migration directory have no dependency on it. G0 and G1 require separate approval. [Master plan](../../docs/plan.md) · [Storage ADR](../../docs/adr/ADR-003-relational-metadata.md)

## Data contract

Every reference to a workspace-owned resource includes its workspace UUID. A person has a stable opaque ID, append-only profile revisions and optional document-scoped external identities. A citation names a source and locator. A sourced event can express an exact date, a bounded range or unknown bounds. An unknown biological parent is represented by an absent edge. Different claims about the same parent can live in separate hypotheses.

Each snapshot belongs to one hypothesis and selects exact person revisions, including isolated people. Events and relationship assertions belong to that snapshot. Each relationship records its type, status, citation and optional researcher assessment. The selected graph contains only accepted biological relationships in a sealed snapshot. Construct a revision in one transaction:

1. Create any new person IDs, profile revisions, source and citation records.
2. Insert an open snapshot and its person memberships. For a correction, copy the retained memberships, events and relationships from the prior sealed revision. Apply corrections while building the new rows.
3. Set the new snapshot's `sealed` field to true. Sealing checks the entire selected biological graph for directed cycles and excess parents. Shared ancestors with multiple paths are valid. Use a different hypothesis ID for an independent alternative.
4. Commit and read `selected_parents` using both workspace and snapshot IDs. Roll back the open transaction on a validation error. To recover a committed draft, remove a draft claim and insert its corrected replacement, then retry sealing. To abandon it, delete draft claims and events, memberships and the empty draft in that order. Every membership/claim edit locks the snapshot. A sealed version cannot be changed or removed.

The forward edge uniqueness constraint also supports descendant lookup. A reverse index supports parent lookup. A real deployment still needs authenticated service writes, actor/audit records, per-purpose data and field access, transaction retries, sample consent and worker projection. PostgreSQL superusers, roles with `BYPASSRLS`, and table owners can bypass the prototype row policies. To exercise those policies the test explicitly switches to a non-owner database role. Membership maps trusted database principals to workspaces. The application authentication and pooled connection identity model remain open under ADR-009. Database administrators provision membership separately. The trusted writer role can both edit and seal its own workspace snapshots. Its mutation triggers need column-level update access to the sealed flag. Grant consumers only the schema and table/view privileges their roles require. Distinct editor and publisher capabilities and enforcement by a connection pool require separate design and tests before integration.

## Reproduce

Use a disposable database. Applying the schema fails if its namespace already exists. The rollback enumerates the prototype objects and refuses external dependents. Run the following from the repository root. The container uses in-memory storage, a local Unix socket and an isolated network namespace.

```bash
db=dacia-pro5-pedigree-review
image=postgres@sha256:f9cf3e1f0066f0eb0c48707d864f0ac5941e9ff454a072077d97a4d278d07d73
docker run -d --rm --name "$db" --network none --tmpfs /var/lib/postgresql/data \
  -e POSTGRES_HOST_AUTH_METHOD=trust "$image"
until docker exec "$db" sh -c 'test "$(cat /proc/1/comm)" = postgres && pg_isready -q -U postgres'; do sleep 1; done
db_psql() { docker exec -i "$db" psql -X -v ON_ERROR_STOP=1 -U postgres "$@"; }
db_psql -f - < prototypes/pedigree/apply.sql
db_psql -f - < prototypes/pedigree/test.sql
python3 prototypes/pedigree/test_concurrency.py docker exec -i "$db" psql -U postgres
for size in 1000 10000; do
  db_psql -v profile_count="$size" -f - < prototypes/pedigree/traversal.sql
done
db_psql -f - < prototypes/pedigree/rollback.sql
db_psql -Atc "SELECT to_regnamespace('pedigree_draft') IS NULL"
db_psql -f - < prototypes/pedigree/apply.sql
db_psql -f - < prototypes/pedigree/test.sql
docker stop "$db"
```

On an existing disposable PostgreSQL 17 server, substitute `psql -X -v ON_ERROR_STOP=1` with a local test connection for `db_psql`. The SQL test creates a transaction-local test role and requires a suitably privileged fixture administrator. The two-connection test takes a psql command as arguments and leaves one synthetic workspace for the rollback.

## Review evidence

On 2026-12-02 the apply, SQL assertions, two-session checks, rollback and reapply ran on PostgreSQL 17.12, x86_64 Alpine, Docker Engine 29.9.2. The rollback returned true for absence of the namespace. A backend reviewer independently ran the SQL assertions and five concurrency scenarios, rolled back the schema, checked its absence, and reapplied it in a separate database. Their review identified committed draft recovery and publisher privileges, addressed in this version. Architecture, science and security acceptance reviews are pending. The SQL fixture uses fixed generated IDs and no DNA. The concurrency test generates unique opaque IDs on each run and synchronizes on observed database locks.

| Scenario | Observed outcome |
|---|---|
| Eleven children, uneven grandchildren, one designated childless branch, two paths to a shared descendant | Correct local edge count, node retention and path count |
| Adoptive, social and proposed biological links | Cited claims retained and excluded from the selected biological view |
| Competing biological hypothesis, profile correction | Alternative sealed separately and earlier profile revision preserved |
| Self-edge, three accepted biological parents or three-node cycle | Self-edge rejected on insert, invalid biological graph rejected at seal |
| Cross-workspace citation, member, write, role grant and guessed IDs | Foreign key or RLS rejected invalid writes. Reader saw only its workspace, including when snapshot and relationship IDs collided across workspaces |
| Committed invalid draft | Correcting a draft allowed publication. Removing an abandoned draft permitted a new revision at the same position. Sealed history rejected edits and deletion |
| Concurrent seal and edge insert | At READ COMMITTED the first seal rejected a waiting insert, a committed third parent prevented sealing, and a valid committed edge appeared in the waiting seal. At REPEATABLE READ and SERIALIZABLE a waiter with a stale snapshot failed with SQLSTATE 40001 |
| Schema removal and fresh install | Rollback removed the namespace, reapply and SQL assertions passed |

### Traversal measurements

A balanced tree with one known parent per child was generated without randomness. Each traversal stopped after four generations and returned 31 descendants or five ancestors including the start. These were single warm-cache executions on a shared Xeon Platinum 8573C, Linux 6.18.64, on the stated PostgreSQL and Docker versions, with tmpfs and JIT disabled. Both cases used the forward unique index for descendants and the reverse child index for ancestors.

| Profiles | Add members | Add edges | Seal snapshot | Descendant SQL execution | Ancestor SQL execution |
|---:|---:|---:|---:|---:|---:|
| 1,000 | 93.2 ms | 141.6 ms | 19.0 ms | 1.905 ms | 0.116 ms |
| 10,000 | 445.8 ms | 958.3 ms | 304.6 ms | 0.821 ms | 0.195 ms |

The elapsed insert/seal times include trigger work. The traversal times are from `EXPLAIN ANALYZE` and exclude planning, API handling, authorization by a pooled application, disk and competing users. Repeated measurements, distorted or dense pedigrees, cold caches and whole-system latency remain open. No p95 or service target follows from these two queries.

### Remaining work

Backend and science reviewers still need to evaluate the graph semantics. The prototype supports one citation per event or assertion. Source reliability, import previews, GEDCOM loss reporting, merge/unmerge, duplicate review and individual field permissions remain WP-02/03 work. The database seals a genealogy graph. Freezing eligible samples, consent and engine inputs belongs to WP-06/08. Replaying static SQL fixtures provides no evidence about GEDCOM round trips, real-data controls or human inference accuracy.

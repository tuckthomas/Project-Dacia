# WP-01 candidate development environment

**Draft / synthetic-only. G0 and G1 remain blocked.** These files establish the initial topology, not a validated release. The API exposes a liveness endpoint only; the worker is intentionally idle; PostgreSQL is not yet connected to application code. There is no authentication, queue, upload, inference or genotype storage implementation. Do not expose the stack beyond local development.

## Candidate tools
Rust 1.90, Node 22, PostgreSQL 17, Docker Compose v2. Versions/image tags are proposals, not verified pins. WP-00/01 must confirm compatible exact versions, generate and review lockfiles, audit licenses and vulnerabilities, and pin image digests.

## Local launch (pending clean-host verification)
1. Check out the WP-01 branch.
2. Copy .env.example to .env and set a unique local-only POSTGRES_PASSWORD; never commit it.
3. Run `docker compose config --quiet`, then `docker compose up --build`.
4. Open http://127.0.0.1:5173; request http://127.0.0.1:8080/healthz.
5. Stop with `docker compose down`. Do not use volume deletion against anything except a verified disposable synthetic environment.

Without Docker: install candidate toolchains; run `cargo run -p dacia-api`; in another shell run `cd apps/web && npm install && npm run dev`. Install dependencies locally, review the resulting lockfiles before committing. Run `bash scripts/check.sh` after dependencies are installed. The synthetic pedigree generator emits fictional labels only to stdout: `python3 scripts/generate_synthetic_pedigree.py`.

## Pending evidence / tasks
- [ ] Run formatter, Clippy, Rust tests, frontend typecheck and production build.
- [ ] Generate reviewed Cargo.lock and package-lock.json; enforce locked installs and reproducible CI.
- [ ] Add SQLx persistence/migration harness, DB readiness, durable queue and worker isolation after contracts are approved.
- [ ] Verify Compose build, API and web smoke tests, restart, failed migration and rollback.
- [ ] Add dependency audit, secret scanning, CI and SBOM. Do not configure secrets or hosted real-data tests.
- [ ] Verify production security (G2) separately: TLS, access, encryption, consent, backup/restore, isolated workers.
- [ ] Independent reviewer confirms acceptance before merging; no gate is passed by scaffold alone.

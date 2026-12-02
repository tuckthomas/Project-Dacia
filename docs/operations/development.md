# Local development

This is a synthetic-only development stack. Docker Compose runs PostgreSQL, the API, Vite, and an idle worker. The API uses the checked-in generated synthetic pedigree JSON (also compiled into the API binary) and persists its demo copy in PostgreSQL. The worker does not consume jobs or perform genetic processing. There is no authentication or real-data workflow; do not expose this stack beyond local development.

## Compose quickstart

Requirements: Docker with Compose v2 and Python 3.

From the repository root:

```sh
bash scripts/dev.sh
```

On first run, the script creates a mode-0600 local `.env` with a random password if `.env` does not exist, validates Compose configuration, builds and starts the services, then checks the UI and API through Vite's `/api` proxy with `scripts/check_demo.py`. It does not print the password. Keep `.env` untracked and do not copy its contents into logs or messages.

For Codex Cloud or another HTTPS-inspecting Linux build environment with the system CA bundle at `/etc/ssl/certs/ca-certificates.crt`, use:

```sh
DACIA_BUILD_CA_FILE=/etc/ssl/certs/ca-certificates.crt bash scripts/dev.sh
```

The bundle is passed to image build steps as a BuildKit secret; it is not copied into the images. For local verification, `scripts/dev.sh` runs `scripts/check_demo.py` through the Vite proxy; `bash scripts/check.sh` runs the repository's Rust and web checks.

Open <http://127.0.0.1:5173>. The API is published on <http://127.0.0.1:8100> by default; for example, <http://127.0.0.1:8100/readyz> reports database-backed readiness. The Vite proxy forwards `/api/*` to the API. Set `DACIA_API_PORT` in `.env` to change the host API port.

Stop the stack with:

```sh
docker compose down
```

This preserves the disposable local database volume for the next run. Do not use `docker compose down -v` unless intentionally deleting that local development database.

## Native API and web

Requirements: Rust 1.90.0, Node.js 22, npm, and a local PostgreSQL database. Create a local development database and a role that can apply the demo migration. The ignored SQLx migration rollback test creates a disposable database, so its test role needs `CREATEDB`; use only a disposable development instance for that test.

In one shell, set `DATABASE_URL` to the local database URL and start the API on port 8101:

```sh
DATABASE_URL='postgresql://<local-role>:<local-password>@127.0.0.1:5432/<local-database>' DACIA_BIND=127.0.0.1:8101 cargo run --locked -p dacia-api
```

Without `DACIA_BIND`, the native API defaults to `127.0.0.1:8080`. In another shell, install the locked web dependencies and start Vite with its proxy target set to the API address:

```sh
npm --prefix apps/web ci
DACIA_API_TARGET=http://127.0.0.1:8101 npm --prefix apps/web run dev -- --host 127.0.0.1
```

The web app listens on port 5173 and proxies `/api` to the `DACIA_API_TARGET` value. Check it with:

```sh
python3 scripts/check_demo.py
```

`check_demo.py` validates the Vite page, readiness endpoint, and exact synthetic pedigree response through the proxy. Its default base URL is `http://127.0.0.1:5173`.

## Checks and current limits

Run `bash scripts/check.sh` for the fixture consistency check, Rust format/Clippy/tests, and web production build. The SQLx migration rollback integration test is ignored unless a `DATABASE_URL` is supplied; it needs `CREATEDB` and must target a disposable PostgreSQL instance.

The current demo is not a completed application foundation: there is no authentication, uploads, genotype storage, inference, durable queue, or worker execution. A healthy API and successful demo check do not pass G0, G1, G2, or scientific validation gates. Production deployment and real-data use remain out of scope pending the required architecture, security, privacy, and validation reviews.

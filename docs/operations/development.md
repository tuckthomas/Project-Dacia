# Local development

This local, single-operator stack serves built-in synthetic data. Docker Compose starts PostgreSQL, the Rust API and reconstruction worker, and the web application. PostgreSQL stores the demo pedigree, job history, attempts, and completed results. The stack binds its published ports to loopback. Authentication and real-data uploads remain outside this deployment.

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

## Run a reconstruction

Open **Research reports**, choose a family, and use the live reconstruction controls. The native Mendelian method reports which allele copies the measured relatives force under the documented inheritance assumptions. The optional Olt linked study uses a different family cohort and reports model predictions. Each completed job returns its input version and calls for all 2,464 catalog markers. The downloadable research reports retain their original published study results. [Native algorithm and observation inputs](../../crates/reconstruction/README.md) · [Operator setup for linked Olt inference](../../experiments/linked-family-comparison/olt/live-worker/README.md)

The API stores a request before returning HTTP 202. An identical request joins an active job. Submitting after completion creates a fresh run. Cancel from the live controls, or retrieve status and results using the job ID. The queue admits up to 32 active jobs. Each worker claims one compatible job at a time, executes it in a child process, and renews its database lease. Cancellation invalidates the lease. A stopped or failed worker can be replaced, with at most three attempts and a single published result per job. A worker that restarts can claim pending work as soon as the database is available. [Job API](../../api/reconstructions.openapi.json)

Compose uses release-mode Rust binaries. It requests one CPU, 512 MiB, and 96 processes for the worker and attaches it only to the internal storage network. Enforcement of the CPU, memory, and process limits depends on Docker having a cgroup driver. The worker restarts after an unexpected exit and executes one reconstruction at a time. Its 128 MiB temporary filesystem holds private per-attempt working files and is cleared when the container stops.

For linked Olt jobs, mount the operator's installation read-only into the worker, set its executable and checksum there, and set the matching checksum on the API. The API offers the linked method while a matching worker is checking in. Supply those machine-specific settings in a private Compose override and start the app with `DACIA_WORKER_COMPOSE_FILE=/absolute/path/to/override.yaml bash scripts/dev.sh`. The default deployment runs the native method without any operator files.

During the deployed recovery check, a browser started a linked run from Elena's report. A SIGKILL to the supervisor terminated its first attempt. Docker restarted the worker automatically, the second attempt completed under the original job ID, and reloading the report restored the marker probabilities. The worker's temporary filesystem was empty after completion. [Browser check](../../tests/web/test_reconstructions.py) · [Queue recovery tests](../../tests/api_contract/test_reconstructions.py)

## Native API and web

When Docker Desktop or the Docker daemon is unavailable (including native Windows workstations without admin elevation), start the full local stack—embedded PostgreSQL (`pgserver` in `data/dev-pgdata`), `dacia-api`, `dacia-worker`, and Vite—automatically with:

```sh
python scripts/dev.py --native --detach
```

On Windows PowerShell:

```powershell
.\scripts\dev.ps1 --detach
```

Stop the detached native stack with `python scripts/dev.py --stop` (or `.\scripts\dev.ps1 --stop`), or omit `--detach` to run attached in the current terminal. `bash scripts/dev.sh` also falls back to `scripts/dev.py --native --detach` automatically when `docker info` is unreachable.

To run each process manually instead, use Rust 1.90.0, Node.js 22+, npm, and a local PostgreSQL database. Create a local development database and a role that can apply the demo migration. The ignored SQLx migration rollback test creates a disposable database, so its test role needs `CREATEDB`; use only a disposable development instance for that test.

In one shell, set `DATABASE_URL` to the local database URL and start the API on port 8101:

```sh
DATABASE_URL='postgresql://<local-role>:<local-password>@127.0.0.1:5432/<local-database>' DACIA_BIND=127.0.0.1:8101 cargo run --locked -p dacia-api
```

Without `DACIA_BIND`, the native API defaults to `127.0.0.1:8080`. For live jobs, also run `cargo run --locked -p dacia-worker` with the same `DATABASE_URL` as the API. In another shell, install the locked web dependencies and start Vite with its proxy target set to the API address:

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

The current worker operates on the packaged synthetic cohorts. Production deployment, authentication, sample authorization, and processing user-supplied genetic files require the architecture, security, privacy, and validation reviews in the project plan.

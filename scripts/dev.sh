#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON_BIN=python3
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    PYTHON_BIN=python
fi
if ! command -v docker >/dev/null 2>&1 || [[ -z "$(docker info --format '{{.ServerVersion}}' 2>/dev/null || true)" ]]; then
    echo "Docker daemon unavailable; starting native local development stack..."
    if [[ $# -eq 0 ]]; then
        exec "$PYTHON_BIN" scripts/dev.py --native --detach
    fi
    exec "$PYTHON_BIN" scripts/dev.py --native "$@"
fi
# Create local credentials only for a new development stack.
if [[ ! -e .env ]]; then
    "$PYTHON_BIN" - <<'PY'
import os
import secrets
with os.fdopen(os.open('.env', os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w') as config:
    config.write(f"POSTGRES_USER=dacia\nPOSTGRES_DB=dacia\nPOSTGRES_PASSWORD={secrets.token_hex(32)}\n")
PY
fi
compose=(docker compose -f compose.yaml)
if [[ -n "${DACIA_BUILD_CA_FILE:-}" ]]; then
    compose+=(-f infra/compose.build-ca.yaml)
fi
if [[ -n "${DACIA_WORKER_COMPOSE_FILE:-}" ]]; then
    compose+=(-f "$DACIA_WORKER_COMPOSE_FILE")
fi
"${compose[@]}" config --quiet
"${compose[@]}" up --build --detach --wait
python3 scripts/check_demo.py

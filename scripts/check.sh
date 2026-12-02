#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
cargo fmt --all -- --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
cd apps/web
# Install dependencies once locally; use npm ci after the reviewed lockfile lands.
npm run typecheck
npm run build

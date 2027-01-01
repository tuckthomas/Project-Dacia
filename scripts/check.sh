#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/generate_synthetic_pedigree.py | diff -u fixtures/synthetic/pedigree.json -
cargo fmt --all -- --check
# Show Cargo's required lockfile changes when a locked check fails in CI.
if [[ "${GITHUB_ACTIONS:-}" == true ]] && ! cargo metadata --locked --format-version 1 >/dev/null; then
    cargo metadata --format-version 1 >/dev/null
    git diff -- Cargo.lock
    exit 1
fi
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace
if [[ -n "${DATABASE_URL:-}" ]]; then
    cargo test --locked --workspace -- --ignored
else
    echo "PostgreSQL integration tests skipped. Set DATABASE_URL to a disposable development database."
fi
npm --prefix apps/web ci --no-audit --no-fund
npm --prefix apps/web run build
npm --prefix apps/web test
python3 -B -m unittest discover -s tests/science -v
python3 -B -m unittest discover -s prototypes/markers -v
python3 -B -m unittest discover -s prototypes/consent -v
python3 -B -m unittest discover -s engines/adapters -p 'test_discover.py' -v
python3 -B -m unittest discover -s tests/distribution -v
python3 -B -m unittest discover -s tests/wallachia -v
python3 -B -m unittest discover -s experiments/wallachia-evidence/qa -v
python3 -B scripts/generate_transylvanian_dna.py --check
python3 -B fixtures/synthetic/transylvania/study.py --check
python3 -B fixtures/synthetic/olt/generate.py --check
python3 -B fixtures/synthetic/olt/experiment.py --check
python3 -B crates/reconstruction/prepare.py --check
python3 -B experiments/linked-family-comparison/olt/recap/verify.py
python3 -B experiments/linked-family-comparison/olt/recap/ibd/check_evidence.py
python3 -B experiments/linked-family-comparison/build_summary.py --check
python3 -B scripts/build_example_reports.py --check
python3 -B -m unittest discover -s tests/reports -v

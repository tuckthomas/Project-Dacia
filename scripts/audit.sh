#!/usr/bin/env bash
# Linux x86-64 development/CI scanner binaries, pinned by release SHA-256.
set -euo pipefail
cd "$(dirname "$0")/.."
audit_dir=$(mktemp -d)
trap 'rm -rf -- "$audit_dir"' EXIT
curl -fsSL https://github.com/rustsec/rustsec/releases/download/cargo-audit/v0.23.0/cargo-audit-x86_64-unknown-linux-gnu-v0.23.0.tgz -o "$audit_dir/audit.tgz"
curl -fsSL https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz -o "$audit_dir/gitleaks.tgz"
(
    cd "$audit_dir"
    echo 'b77993532b253fcbf550996d7716465ec3d734d4e74e7f87bfb65a19add0fb59  audit.tgz' | sha256sum -c
    echo '551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb  gitleaks.tgz' | sha256sum -c
    tar xzf audit.tgz cargo-audit-x86_64-unknown-linux-gnu-v0.23.0/cargo-audit
    tar xzf gitleaks.tgz gitleaks
)
"$audit_dir/gitleaks" git --redact --no-banner .
npm --prefix apps/web audit
"$audit_dir/cargo-audit-x86_64-unknown-linux-gnu-v0.23.0/cargo-audit" audit

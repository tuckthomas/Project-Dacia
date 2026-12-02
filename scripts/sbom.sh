#!/usr/bin/env bash
# Inventory the committed source tree, excluding local caches, build outputs and .env.
set -euo pipefail
cd "$(dirname "$0")/.."
scan_dir=$(mktemp -d)
trap 'rm -rf -- "$scan_dir"' EXIT
curl -fsSL https://github.com/anchore/syft/releases/download/v1.57.2/syft_1.57.2_linux_amd64.tar.gz -o "$scan_dir/syft.tgz"
(
    cd "$scan_dir"
    echo 'ad92bd3ec1b94a3df01d4d0aec199afa9c42b72e86da436ff5f837914d32706b  syft.tgz' | sha256sum -c >&2
    tar xzf syft.tgz syft
    mkdir source
)
git archive HEAD | tar -x -C "$scan_dir/source"
SYFT_CHECK_FOR_APP_UPDATE=false "$scan_dir/syft" "dir:$scan_dir/source" --source-name project-dacia --source-version "$(git rev-parse HEAD)" -o spdx-json

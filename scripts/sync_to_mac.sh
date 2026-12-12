#!/usr/bin/env bash
# Packs the full git history into a bundle for transfer to the Mac working copy.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=/mnt/user-data/outputs/bda-sync
mkdir -p "$OUT"
git bundle create "$OUT/cloud.bundle" --all >/dev/null 2>&1
echo "$OUT/cloud.bundle $(git rev-parse --short HEAD)"

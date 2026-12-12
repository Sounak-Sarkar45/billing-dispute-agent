#!/usr/bin/env bash
# Packs the full git history into a bundle for transfer to the Mac working copy.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=/mnt/user-data/outputs/bda-sync
mkdir -p "$OUT"
SHA="$(git rev-parse --short HEAD)"
git bundle create "$OUT/cloud-$SHA.bundle" --all >/dev/null 2>&1
echo "$OUT/cloud-$SHA.bundle"

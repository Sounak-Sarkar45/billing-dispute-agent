#!/usr/bin/env bash
# Pushes secrets from .env into GCP Secret Manager.
# Validates each value first; never prints secret values.
set -euo pipefail
cd "$(dirname "$0")/.."

[[ -f .env ]] || { echo "ERROR: .env not found"; exit 1; }

get() { grep -E "^$1=" .env | tail -n1 | cut -d= -f2- | tr -d '\r\n"'"'" | sed 's/[[:space:]]*$//'; }

PROJECT="$(get GCP_PROJECT_ID)"
[[ -n "$PROJECT" ]] || { echo "ERROR: GCP_PROJECT_ID is empty in .env"; exit 1; }

prefix_for() { case "$1" in ANTHROPIC_API_KEY) echo "sk-ant-";; STRIPE_SECRET_KEY) echo "sk_test_";; esac; }

KEYS="ANTHROPIC_API_KEY STRIPE_SECRET_KEY"

# 1) Validate everything before touching Secret Manager
for KEY in $KEYS; do
  VAL="$(get "$KEY")"
  if [[ -z "$VAL" ]]; then echo "ERROR: $KEY is empty in .env"; exit 1; fi
  if [[ "$VAL" != "$(prefix_for "$KEY")"* ]]; then
    echo "ERROR: $KEY must start with $(prefix_for "$KEY") (Stripe must be a TEST-mode key)"; exit 1
  fi
done

# 2) Push
for KEY in $KEYS; do
  VAL="$(get "$KEY")"
  if ! gcloud secrets describe "$KEY" --project "$PROJECT" >/dev/null 2>&1; then
    gcloud secrets create "$KEY" --project "$PROJECT" --replication-policy=automatic >/dev/null
    echo "created secret $KEY"
  fi
  printf '%s' "$VAL" | gcloud secrets versions add "$KEY" --project "$PROJECT" --data-file=- >/dev/null
  echo "OK  $KEY -> new version added (${#VAL} chars)"
done

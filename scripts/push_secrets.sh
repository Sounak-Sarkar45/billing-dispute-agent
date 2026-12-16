#!/usr/bin/env bash
# Pushes secrets from .env into GCP Secret Manager. Validates every value first; never prints them.
#   ./scripts/push_secrets.sh            Anthropic key and account Stripe key
#   ./scripts/push_secrets.sh --tenants  per-tenant Stripe read and write keys
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -f .env ]] || { echo "ERROR: .env not found"; exit 1; }
get() { grep -E "^$1=" .env | tail -n1 | cut -d= -f2- | tr -d '\r\n"'"'" | sed 's/[[:space:]]*$//'; }
PROJECT="$(get GCP_PROJECT_ID)"; [[ -n "$PROJECT" ]] || { echo "ERROR: GCP_PROJECT_ID is empty"; exit 1; }

# pairs of  ENV_NAME:SECRET_NAME:REQUIRED_PREFIX(es, | separated)
if [[ "${1:-}" == "--tenants" ]]; then
  PAIRS=""
  for X in A B C; do
    PAIRS="$PAIRS STRIPE_TENANT_${X}_READ_KEY:STRIPE_READ_TENANT_${X}:rk_test_"
    PAIRS="$PAIRS STRIPE_TENANT_${X}_WRITE_KEY:STRIPE_WRITE_TENANT_${X}:rk_test_"
  done
else
  PAIRS="ANTHROPIC_API_KEY:ANTHROPIC_API_KEY:sk-ant- STRIPE_SECRET_KEY:STRIPE_SECRET_KEY:sk_test_"
fi

for P in $PAIRS; do                     # 1) validate everything before touching Secret Manager
  ENV="${P%%:*}"; REST="${P#*:}"; PREFIX="${REST#*:}"; VAL="$(get "$ENV")"
  [[ -n "$VAL" ]] || { echo "ERROR: $ENV is empty in .env"; exit 1; }
  [[ "$VAL" == "$PREFIX"* ]] || { echo "ERROR: $ENV must start with $PREFIX (test-mode restricted key)"; exit 1; }
done
for P in $PAIRS; do                     # 2) push
  ENV="${P%%:*}"; REST="${P#*:}"; NAME="${REST%%:*}"; VAL="$(get "$ENV")"
  gcloud secrets describe "$NAME" --project "$PROJECT" >/dev/null 2>&1 || \
    { gcloud secrets create "$NAME" --project "$PROJECT" --replication-policy=automatic >/dev/null; echo "created secret $NAME"; }
  printf '%s' "$VAL" | gcloud secrets versions add "$NAME" --project "$PROJECT" --data-file=- >/dev/null
  echo "OK  $NAME <- $ENV (${#VAL} chars)"
done

#!/usr/bin/env bash
# Deploys the Dispute API (REST, console, widget, Slack callbacks, hosted runner) to Cloud Run.
#   ./scripts/deploy_api.sh
# Run scripts/provision_api.py first (it writes BDA_DATABASE_URL, BDA_SERVER_SECRET, DEMO_WIDGET_KEY_TENANT_A).
# Secrets go from .env to Secret Manager (a new version only when the value changed) and are never printed.
# The service runs as its own service account, which can read only the secrets listed here; it is the only
# service holding the Stripe write keys (the MCP server has the read keys only).
set -euo pipefail
cd "$(dirname "$0")/.."
val() { grep -E "^$1=" .env | head -1 | cut -d= -f2- || true; }
PROJECT="$(val GCP_PROJECT_ID)"; REGION="$(val GCP_REGION)"
SERVICE=bda-api
SA="bda-api@${PROJECT}.iam.gserviceaccount.com"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT}/cloud-run-source-deploy/${SERVICE}:$(git rev-parse --short HEAD)"

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com iam.googleapis.com --project "$PROJECT" >/dev/null
gcloud iam service-accounts describe "$SA" --project "$PROJECT" >/dev/null 2>&1 || \
  gcloud iam service-accounts create bda-api --project "$PROJECT" --display-name "Billing Dispute API" >/dev/null

push() {   # push .env value $1 to secret $1 when it differs from the latest version
  local name="$1" v; v="$(val "$name")"
  [[ -z "$v" ]] && return 1
  if gcloud secrets describe "$name" --project "$PROJECT" >/dev/null 2>&1; then
    if [[ "$(gcloud secrets versions access latest --secret "$name" --project "$PROJECT" 2>/dev/null)" != "$v" ]]; then
      printf '%s' "$v" | gcloud secrets versions add "$name" --project "$PROJECT" --data-file=- >/dev/null
      echo "  $name: new version"
    else echo "  $name: unchanged"; fi
  else
    printf '%s' "$v" | gcloud secrets create "$name" --project "$PROJECT" --replication-policy automatic --data-file=- >/dev/null
    echo "  $name: created"
  fi
}

echo "secrets:"
SECRETS=(ANTHROPIC_API_KEY STRIPE_READ_TENANT_A STRIPE_READ_TENANT_B STRIPE_READ_TENANT_C
         STRIPE_WRITE_TENANT_A STRIPE_WRITE_TENANT_B STRIPE_WRITE_TENANT_C)
for S in BDA_DATABASE_URL BDA_SERVER_SECRET; do
  push "$S" || { echo "  $S missing in .env: run scripts/provision_api.py first"; exit 1; }
  SECRETS+=("$S")
done
for S in FRESHDESK_API_KEY DEMO_WIDGET_KEY_TENANT_A DEMO_WIDGET_KEY_TENANT_B DEMO_WIDGET_KEY_TENANT_C \
         SLACK_BOT_TOKEN SLACK_SIGNING_SECRET; do
  if push "$S"; then SECRETS+=("$S"); else echo "  $S: not set, feature off"; fi
done
MAP=""
for S in "${SECRETS[@]}"; do
  gcloud secrets add-iam-policy-binding "$S" --project "$PROJECT" --member "serviceAccount:${SA}" \
    --role roles/secretmanager.secretAccessor >/dev/null
  MAP+="${S}=${S}:latest,"
done

echo "building ${IMAGE}"
gcloud builds submit --project "$PROJECT" --region "$REGION" --config cloudbuild.api.yaml \
  --substitutions "_IMAGE=${IMAGE}" . >/dev/null

# One instance at most: the runner's worker threads and the cost stay bounded. CPU stays allocated so a dispute
# keeps running after the request that filed it has returned; the instance still scales to zero when idle.
gcloud run deploy "$SERVICE" --image "$IMAGE" --project "$PROJECT" --region "$REGION" \
  --service-account "$SA" --allow-unauthenticated --min-instances 0 --max-instances 1 --no-cpu-throttling \
  --cpu 1 --memory 1Gi --concurrency 40 --timeout 300 --set-env-vars BDA_WORKERS=4 \
  --set-secrets "${MAP%,}" --quiet >/dev/null

URL="$(gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" --format='value(status.url)')"
echo "API_URL=${URL}"
echo "console:  ${URL}/console/"
echo "widget demos: ${URL}/demo/tenant-a  ${URL}/demo/tenant-b  ${URL}/demo/tenant-c"
echo "Slack interactivity URL: ${URL}/slack/interactions"

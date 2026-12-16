#!/usr/bin/env bash
# Deploys the read-only Billing MCP server to Cloud Run (scale to zero, max 2 instances).
#   ./scripts/deploy_mcp.sh           data from the synthetic dataset
#   ./scripts/deploy_mcp.sh --stripe  data from each tenant's Stripe sandbox (read-only keys from Secret Manager)
set -euo pipefail
cd "$(dirname "$0")/.."
PROJECT="$(grep -E '^GCP_PROJECT_ID=' .env | cut -d= -f2-)"
REGION="$(grep -E '^GCP_REGION=' .env | cut -d= -f2-)"
SERVICE=bda-billing-mcp

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com --project "$PROJECT"

EXTRA=()
if [[ "${1:-}" == "--stripe" ]]; then
  NUM="$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')"
  SA="${NUM}-compute@developer.gserviceaccount.com"
  for X in A B C; do   # the service may read only the three read-only keys, nothing else
    gcloud secrets add-iam-policy-binding "STRIPE_READ_TENANT_${X}" --project "$PROJECT" \
      --member "serviceAccount:${SA}" --role roles/secretmanager.secretAccessor >/dev/null
  done
  EXTRA=(--set-env-vars BDA_SOURCE=stripe
         --set-secrets "STRIPE_READ_TENANT_A=STRIPE_READ_TENANT_A:latest,STRIPE_READ_TENANT_B=STRIPE_READ_TENANT_B:latest,STRIPE_READ_TENANT_C=STRIPE_READ_TENANT_C:latest")
fi

# Google IAM auth is off because Anthropic's MCP connector cannot present Google identity tokens.
# Every /mcp request must carry a per-tenant bearer token; anything else gets HTTP 401.
gcloud run deploy "$SERVICE" --source . --project "$PROJECT" --region "$REGION" \
  --allow-unauthenticated --min-instances 0 --max-instances 2 --cpu 1 --memory 512Mi \
  --concurrency 40 --timeout 60 --quiet ${EXTRA[@]+"${EXTRA[@]}"}

URL="$(gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" --format='value(status.url)')"
gcloud run services update "$SERVICE" --project "$PROJECT" --region "$REGION" \
  --update-env-vars "BDA_ALLOWED_HOSTS=${URL#https://}" --quiet >/dev/null
echo "MCP_SERVER_URL=${URL}/mcp"

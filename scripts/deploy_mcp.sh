#!/usr/bin/env bash
# Deploys the read-only Billing MCP server to Cloud Run (scale to zero, max 2 instances).
# Run from the project root on a machine with gcloud signed in.
set -euo pipefail
cd "$(dirname "$0")/.."
PROJECT="$(grep -E '^GCP_PROJECT_ID=' .env | cut -d= -f2-)"
REGION="$(grep -E '^GCP_REGION=' .env | cut -d= -f2-)"
SERVICE=bda-billing-mcp

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com --project "$PROJECT"

# Google IAM auth is off because Anthropic's MCP connector cannot present Google identity tokens.
# Every /mcp request must carry a per-tenant bearer token; anything else gets HTTP 401.
gcloud run deploy "$SERVICE" --source . --project "$PROJECT" --region "$REGION" \
  --allow-unauthenticated --min-instances 0 --max-instances 2 --cpu 1 --memory 512Mi \
  --concurrency 40 --timeout 60 --quiet

URL="$(gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" --format='value(status.url)')"
HOST="${URL#https://}"
# Pin DNS-rebinding protection to the service's own hostname.
gcloud run services update "$SERVICE" --project "$PROJECT" --region "$REGION" \
  --update-env-vars "BDA_ALLOWED_HOSTS=${HOST}" --quiet >/dev/null
echo "MCP_SERVER_URL=${URL}/mcp"

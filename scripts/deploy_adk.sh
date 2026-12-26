#!/usr/bin/env bash
# Deploys the ADK Billing Analyst to Agent Runtime (Gemini Enterprise Agent Platform) in the project's region (Area 6).
#   ./scripts/deploy_adk.sh            create or update; prints the resource name for scripts/adk_compare.py --remote
# Needs: .venv-adk (pip install -r adk/billing_analyst/requirements.txt) and `gcloud auth application-default login`.
# Isolation: the agent runs as its own service account, which can call Gemini and read only the three MCP token
# secrets; the tenant is fixed per session by the caller (session state), as the vaults do on Managed Agents.
# Cost: Agent Runtime's monthly free tier (50 vCPU-hours, 100 GiB-hours) covers the 20-dispute comparison; idle time
# is not billed. Delete it afterwards with: python scripts/adk_teardown.py
set -euo pipefail
cd "$(dirname "$0")/.."
PROJECT="$(grep -E '^GCP_PROJECT_ID=' .env | cut -d= -f2-)"
REGION="$(grep -E '^GCP_REGION=' .env | cut -d= -f2-)"
SA_NAME=bda-adk-analyst
SA="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"

gcloud services enable aiplatform.googleapis.com secretmanager.googleapis.com cloudbuild.googleapis.com \
  --project "$PROJECT"

gcloud iam service-accounts describe "$SA" --project "$PROJECT" >/dev/null 2>&1 || \
  gcloud iam service-accounts create "$SA_NAME" --project "$PROJECT" --display-name "BDA ADK Billing Analyst"
for ROLE in roles/aiplatform.user roles/logging.logWriter roles/monitoring.metricWriter roles/cloudtrace.agent; do
  gcloud projects add-iam-policy-binding "$PROJECT" --member "serviceAccount:${SA}" --role "$ROLE" \
    --condition=None >/dev/null
done

echo "MCP tokens -> Secret Manager (values not printed):"
for X in A B C; do
  S="MCP_TOKEN_TENANT_${X}"
  TENANT="tenant-$(echo "$X" | tr 'A-Z' 'a-z')"
  VAL="$(python3 -c "import json,sys; print(json.load(open('.mcp_tokens.json'))[sys.argv[1]], end='')" "$TENANT")"
  if gcloud secrets describe "$S" --project "$PROJECT" >/dev/null 2>&1; then
    CUR="$(gcloud secrets versions access latest --secret "$S" --project "$PROJECT")"
    [[ "$CUR" == "$VAL" ]] && echo "  $S: unchanged" || { printf %s "$VAL" | gcloud secrets versions add "$S" \
      --project "$PROJECT" --data-file=- >/dev/null; echo "  $S: new version"; }
  else
    printf %s "$VAL" | gcloud secrets create "$S" --project "$PROJECT" --replication-policy automatic \
      --data-file=- >/dev/null
    echo "  $S: created"
  fi
  gcloud secrets add-iam-policy-binding "$S" --project "$PROJECT" --member "serviceAccount:${SA}" \
    --role roles/secretmanager.secretAccessor >/dev/null
done

source .venv-adk/bin/activate
cd adk
adk deploy agent_engine --project "$PROJECT" --region "$REGION" --display_name bda-billing-analyst \
  --description "Billing Analyst (ADK) for the Area 6 platform comparison" --service_account "$SA" \
  --update_if_exists --trace_to_cloud billing_analyst

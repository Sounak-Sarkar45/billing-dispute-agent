# Build Log — Billing Dispute Agent

Chronological, append-only record of every build step and decision. Times are IST.

| # | Time (IST) | Phase | Step | Outcome |
|---|---|---|---|---|
| 1 | 2026-12-12 19:05 | Setup | Stack decided: Python + FastAPI + Postgres + React; Stripe test mode as billing system; Cloud Run + Cloud SQL (asia-south1) in GCP project `billing-dispute-agent-sounak`. | Decision recorded |
| 2 | 2026-12-12 19:12 | Setup | Secrets handling: git-ignored `.env` locally; `scripts/push_secrets.sh` validates all values (non-empty, `sk-ant-` prefix, Stripe `sk_test_` only) before pushing to Secret Manager. Tested against stubbed gcloud: rejects live Stripe key, empty value; strips quotes/CR. | Secrets `ANTHROPIC_API_KEY`, `STRIPE_SECRET_KEY` v1 created |
| 3 | 2026-12-12 19:17 | Setup | gcloud default project and ADC quota project set to `billing-dispute-agent-sounak`. | Verified via `gcloud config list` |
| 4 | 2026-12-12 19:25 | Setup | Connectivity check (no-cost calls). Anthropic `GET /v1/models` → 401: stored key has prefix `sk-ant-usr-`, not a Console API key. Stripe and Google APIs blocked by the dev environment's egress allowlist. | Blocked — awaiting valid key and allowlist |
| 5 | 2026-12-12 19:28 | Setup | Cost guardrails adopted: Anthropic credit $4.78; GCP spend kept minimal. | See docs/COST_POLICY.md |

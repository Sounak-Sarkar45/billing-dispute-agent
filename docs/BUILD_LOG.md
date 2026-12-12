# Build Log — Billing Dispute Agent

Chronological, append-only record of every build step and decision. Times are IST.

| # | Time (IST) | Phase | Step | Outcome |
|---|---|---|---|---|
| 1 | 2026-12-12 19:05 | Setup | Stack decided: Python + FastAPI + Postgres + React; Stripe test mode as billing system; Cloud Run + Cloud SQL (asia-south1) in GCP project `billing-dispute-agent-sounak`. | Decision recorded |
| 2 | 2026-12-12 19:12 | Setup | Secrets handling: git-ignored `.env` locally; `scripts/push_secrets.sh` validates all values (non-empty, `sk-ant-` prefix, Stripe `sk_test_` only) before pushing to Secret Manager. Tested against stubbed gcloud: rejects live Stripe key, empty value; strips quotes/CR. | Secrets `ANTHROPIC_API_KEY`, `STRIPE_SECRET_KEY` v1 created |
| 3 | 2026-12-12 19:17 | Setup | gcloud default project and ADC quota project set to `billing-dispute-agent-sounak`. | Verified via `gcloud config list` |
| 4 | 2026-12-12 19:25 | Setup | Connectivity check (no-cost calls). Anthropic `GET /v1/models` → 401: stored key has prefix `sk-ant-usr-`, not a Console API key. Stripe and Google APIs blocked by the dev environment's egress allowlist. | Blocked — awaiting valid key and allowlist |
| 5 | 2026-12-12 19:28 | Setup | Cost guardrails adopted: Anthropic credit $4.78; GCP spend kept minimal. | See docs/COST_POLICY.md |
| 6 | 2026-12-12 19:40 | Setup | Mac sandbox proxy intercepts `api.anthropic.com` (returns plain-text 401 for any key, no `request-id`). Cloud workspace reaches the real API. Execution moved to cloud workspace; git history synced to the Mac via `git bundle`. | Anthropic, Stripe, Google APIs reachable |
| 7 | 2026-12-12 19:50 | 1 | Studied official Managed Agents reference (core, multiagent, tools/vaults, memory, outcomes, environments, deployments, events). | Notes feed ARCHITECTURE.md |
| 8 | 2026-12-12 19:55 | 1 | Decision: one Stripe sandbox per tenant, 3 tenants; per-tenant read-only restricted key for the billing MCP server. | Recorded |
| 9 | 2026-12-12 20:10 | 1 | Probe run 1: environment, agent create, agent update (v1→v2), stale-version update rejected 409, coordinator with pinned roster — all OK. Memory-store create rejected: HTTP 403 `permission_error`, writes not allowed from restricted-network sandboxes. Probe resources archived. | Design consequence: memory stores provisioned only by the backend control plane |
| 10 | 2026-12-12 20:15 | 1 | Split memory-store provisioning into `spikes/memory_store_provision.py` (runs outside the sandbox); session probe now attach-only. | Awaiting run on Mac |
| 11 | 2026-12-12 20:16 | 1 | Memory store provisioned from the Mac (outside sandbox): `memstore_01He5e5v43HbQK947NeHAfCV`, 1 memory version. | V7 verified |
| 12 | 2026-12-12 20:16 | 1 | Probe run 2 (`20261212T141536Z`, Haiku 5.5, 15-cent cap): coordinator + pinned specialist threads, shared files, read-only memory mount, vault attach, budget, outcome grader (iteration 0 `needs_revision`: numbers as strings; iteration 1 `satisfied`), deliverable download, cron deployment, pause, archive. | All pass; cost USD 0.01 |
| 13 | 2026-12-12 20:20 | 1 | Deployment archive leaves `status: active` with `archived_at` set; unpause after archive → 400. | Backend treats `archived_at` as terminal |
| 14 | 2026-12-12 20:25 | 1 | Google track grounded: `google-adk` 2.16.1 provides `adk deploy agent_engine`, `VertexAiSessionService`, `VertexAiMemoryBankService`, A2A (`A2aAgentExecutor`, `RemoteA2aAgent`), Agent Identity auth provider. | Architecture §8 |
| 15 | 2026-12-12 20:40 | 1 | Wrote ARCHITECTURE.md, TENANCY.md, THREAT_MODEL.md, PLATFORM_VERIFICATION.md. All Mermaid diagrams render (mmdc). | Phase 1 deliverables ready for mentor review |
| 16 | 2026-12-12 20:55 | Data | Synthetic dataset designed: 3 tenants (seat-based, usage-metered, annual + tax), seeded errors in the tenant rating logic and usage pipeline, 20-dispute test set, 3 adversarial disputes, expected alerts. Gold kept in `gold/`, separate from agent inputs. | Generator `src/bda/datagen/generate.py` |
| 17 | 2026-12-12 21:10 | Data | Independent validator written (reads JSON only, recomputes every invoice from subscriptions, contracts, usage and policy). First run 1,504 checks, 0 failures. | `src/bda/datagen/validate.py` |
| 18 | 2026-12-12 21:15 | Data | Mutation testing of the validator: 8/9 corruptions caught; the miss (exempt flag without certificate) exposed a missing integrity rule. Added flag-vs-certificate check: 11/11 caught, 1,534 checks pass. | Validator proven sensitive |
| 19 | 2026-12-12 21:20 | Data | Gold credits match hand calculation for all 20 disputes; generation is byte-deterministic; 10 pytest tests pass. | `docs/DATASET.md` |
| 20 | 2026-12-12 21:45 | 1 | Phase 1 showcase deck (12 slides, speaker notes mapped to PIP Area 1 wording and the 10-minute showcase timing). Built from `presentation/build_phase1_deck.js`; architecture redrawn natively (Mermaid render too dense to present). Visual QA found centred two-line titles, clipped arrow labels and a reversed connector; fixed and re-rendered. | `docs/phase1/Phase1_Showcase_Billing_Dispute_Agent.pptx` |

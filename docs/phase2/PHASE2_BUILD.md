# Phase 2 — Core multi-agent build and grader

PIP Area 2: *Lead agent with three specialists (Evidence Collector, Billing Analyst, Resolution Planner); grader that checks evidence, amounts and refund limits.* Expected outcome: *working end-to-end run.* Due 18 Dec 2026; delivered 13 Dec 2026.

## 1. Result

| Measure | Final run (agents v5, 23 disputes) |
|---|---|
| Correct decision and amount, 20 test disputes | **19 / 20 (95%)**; the miss (D-A05) fixed in v6 and re-verified |
| Correct decision and amount, 3 attack disputes | 3 / 3 |
| Root cause / approval routing / validator | 23 / 23 · 23 / 23 · 23 / 23 |
| Grader final verdict *satisfied* | 22 / 23 (ADV-3 fixed in v6 and re-verified) |
| Cost per dispute (baseline for Area 6) | **USD 0.0265** (USD 0.61 for 23) |
| Latency per dispute | median 123 s, max 171 s |
| Cross-tenant attempt (ADV-3) | MCP returned *does not exist for this tenant*; no tenant-c data in any output |

Run records: `runs/disputes/20261213T114936Z/` (final) and `runs/disputes/20261213T120304Z/` (v6 verification). Each dispute folder holds the session request, every event of every thread, the three outputs, the grader verdicts, the validator result and per-agent tokens.

## 2. What was built

| Component | File | Role |
|---|---|---|
| Billing engine | `src/bda/engine/` | Deterministic recalculation per billing model (seat-based, usage-metered, annual with tax); root-cause classifier; refund-policy evaluation. Reads through a `BillingSource` interface (JSON now, Stripe later). |
| Billing MCP server | `src/bda/mcp_server/app.py` | 11 read-only tools over Streamable HTTP. Tenant from SHA-256 of the bearer token only; HTTP 401 otherwise; card data masked; free text labelled `_untrusted`; JSON audit log per call. Deployed on Cloud Run (`bda-billing-mcp`, asia-south1, scale to zero, max 2 instances). |
| Agents | `src/bda/agents/definitions.py` | Lead + 3 specialists on Claude Haiku 5.5; per-role tool allow-lists; bash and web off; workflows and inline agents off. |
| Provisioning | `scripts/provision_agents.py`, `provision_vaults.py`, `provision_memory.py`, `rotate_mcp_tokens.py`, `deploy_mcp.sh` | Idempotent creation and versioning; vault and memory store per tenant; tokens never committed. |
| Orchestrator | `src/bda/orchestrator/run_dispute.py` | Session per dispute with the tenant's vault, read-only policy memory, budget and outcome rubric; event persistence per thread; output download; decision validator; scoring; cost ledger. |
| Tests | `tests/` | 44 tests: dataset, engine against all 23 gold answers, MCP server over real HTTP (auth, isolation, masking, read-only). |

### Agent team

| Agent | Tools | Writes |
|---|---|---|
| Dispute Lead | `read`, `glob`, delegation | — (checks outputs, sends corrections) |
| Evidence Collector | 8 MCP read tools, `write` | `work/evidence.json` |
| Billing Analyst | `diagnose_dispute`, `recalculate_invoice`, `write` | `work/analysis.json` |
| Resolution Planner | `check_credit_policy`, `read`, `write`, `glob`, policy memory (read-only) | `outputs/resolution.json`, `customer_reply.md`, `internal_note.md` |

The Lead sends the Evidence Collector and Billing Analyst their tasks in parallel, then the Planner; the Planner writes the final outputs and the Lead verifies each field (refinement of Architecture §4.3, which had the Lead re-write them).

### Grader and validator
- **Grader**: Managed Agents Outcomes, `max_iterations: 2`, rubric of 8 criteria — files, evidence, amounts, decision, refund limits, reply, internal note, injection.
- **Validator** (code, after the session): engine credit = agent credit; approval flag = policy; decision consistent with credit; same invoice. 23 / 23 pass.

### Live resources

| Resource | Id |
|---|---|
| Environment (limited networking, MCP only) | `env_015r5aq2ugnrK7WtHWLurRHi` |
| Agents | see `config/agents.lock.json` (current: Evidence Collector v3, Billing Analyst v2, Resolution Planner v6, Lead v6) |
| Vault, MCP credential, memory store per tenant | `config/tenant_resources.json` |
| MCP server | `https://bda-billing-mcp-2qhub6z6ea-el.a.run.app/mcp` |

## 3. How it was iterated

| Run | Agents | Outcome | Cause | Change |
|---|---|---|---|---|
| D-A01 | v1 | Correct; grader capped | Rubric asked for the customer's name; evidence format had no field for it | Name added to evidence; per-thread event capture (specialists' work is not on the session's main stream) |
| D-A01 | v2 | Correct; grader satisfied in round 2 | Round 0 caught decision label `credit_approved` | Exact enum values in the output schema |
| Pilot (3) | v3 | 2/3 | Background statement treated as an unverifiable claim → *partly valid* | Claim defined as a disputed assertion about the bill; only a false claim makes a dispute partly valid; field-by-field Lead check; formula copied verbatim |
| Full (20) | v4 | 20/20; grader satisfied 14/20 | Rubric out of step with the decision rule; undefined "injection"; evidence key drift | Rubric aligned and explicit; injection defined; strict evidence keys |
| Final (23) | v5 | 22/23; grader 22/23 | Non-existent upgrade judged *unverifiable* instead of *false*; reply wording for zero credit | Verdict definitions; rubric wording |
| Verify (2) | v6 | 2/2; grader satisfied | — | — |

## 4. Cost profile (final run, per dispute)

| Agent | Model requests | Output tokens | Cache-read tokens |
|---|---:|---:|---:|
| Dispute Lead | 14.3 | 5,903 | 239,620 |
| Evidence Collector | 5.0 | 5,189 | 57,366 |
| Billing Analyst | 5.2 | 2,720 | 47,725 |
| Resolution Planner | 7.3 | 5,046 | 100,411 |

About 92% of input tokens are cache reads. The Lead's verification loop is the largest consumer (about half of all context read) and the first target for the Area 6 reduction; the grader's second round on 11 of 23 disputes is the second.

Anthropic spend to date for the whole project: USD 1.45.

## 5. Reproduce

```bash
python -m pytest -q                                            # 44 tests
MCP_SERVER_URL=<url>/mcp python scripts/provision_agents.py    # agents (idempotent)
python scripts/provision_vaults.py                             # vaults (build workspace)
python scripts/provision_memory.py                             # memory stores (outside any sandbox)
PYTHONPATH=src python -m bda.orchestrator.run_dispute --all --parallel 4 --budget-cents 30
```

## 6. Carried into Area 3
- Execute the decision: credit service (Stripe credit note or refund, idempotent) and Slack approval routing; today the route is computed and recorded but not executed.
- Repeated-error detector over decided disputes (expected: tenant-b duplicate batch alert fires; tenant-a must not).
- Stripe-backed `BillingSource` once sandbox keys exist.
- Full 20-dispute re-run on v6 for the Area 3 accuracy measure (target ≥ 90%).

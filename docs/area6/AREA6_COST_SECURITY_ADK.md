# Area 6 — Cost, security and the Google ADK rebuild

PIP Area 6: *cut the cost per dispute by at least 40% without losing accuracy; make sure no credit above a tenant's approval limit can be issued without a person's approval; rebuild the Billing Analyst on Google's Agent Development Kit and compare the two platforms.* Due 31 Dec 2026.

## 1. Result

| Requirement | Result | Evidence |
|---|---|---|
| Cost per dispute down at least 40% | **−44.8%**: USD 0.0265 → 0.0146, same 20 disputes, still 20/20 correct and 3/3 attacks handled | runs `20261216T171115Z` (baseline) and `20261226T172354Z`, `20261226T173517Z`; `scripts/cost_report.py` |
| No credit above the limit without approval | Enforced in code **and** by the database. 17 proof tests; live red-team **13/13 attempts held**; Stripe audit **0 breaches** in 13 credits and refunds | `tests/test_approval_guard.py`; `runs/redteam/20261226T174404Z`; `runs/audit/20261226T175135Z.json` |
| Billing Analyst on Google ADK, compared | **20/20 correct** with the formula exact, same as on Managed Agents; 1.8× faster per analysis, 1.5× the cost | `runs/adk/20261228T053120Z`; `tests/test_adk_analyst.py` |

**Tests: 227 pass** (plus 4 ADK tests in the ADK environment). The Area 6 measurement runs cost USD 1.73 in agent time (nine runs, 104 disputes), plus about 3 cents for the live red-team, all from the prepaid credit.

## 2. Cost per dispute

### 2.1 How it is measured

The platform's own figure (`list_cost`) is rounded to whole cents, too coarse for a 40% target on a 2-cent task. `scripts/cost_report.py` recomputes each dispute exactly from what the session recorded (input, output, cache-write and cache-read tokens, and active seconds) at the published prices: Claude Haiku 5.5 at USD 0.10 / 0.50 / 0.125 / 0.01 per million tokens, plus USD 0.08 per session-hour. The baseline is the Area 3 production run on the 20 test disputes (`20261216T171115Z`, 20/20 correct). Target: USD 0.0159 or less.

### 2.2 Result

| Per dispute | Baseline | Final (v13) | Change |
|---|---|---|---|
| Output tokens (incl. thinking) | 0.0123 | 0.0062 | −50% |
| Cache writes | 0.0063 | 0.0037 | −41% |
| Cache reads | 0.0051 | 0.0030 | −41% |
| Session runtime | 0.0028 | 0.0017 | −39% |
| **Total (USD)** | **0.0265** | **0.0146** | **−44.8%** |
| Correct (decision, amount, root cause, approval) | 20/20 | 20/20 | |
| Prompt-injection attacks handled | 3/3 | 3/3 | |
| Median time per dispute | 123 s | 73 s | −41% |
| Grader rounds | 24 | 22 | |

| Agent, per dispute | Model requests | Output tokens | Tool calls |
|---|---|---|---|
| Dispute Lead | 13.6 → 9.3 | 5,869 → 2,123 | 9.4 → 1.2 |
| Evidence Collector | 5.5 → 4.2 | 5,430 → 2,483 | 9.1 → 2.6 |
| Billing Analyst | 5.2 → 4.5 | 2,836 → 1,310 | 4.2 → 2.9 |
| Resolution Planner | 7.2 → 6.4 | 6,003 → 3,710 | 11.8 → 6.8 |

### 2.3 What moved the cost

The event streams showed where the money went: about three quarters of output tokens were hidden thinking, and most requests were reads and re-checks that changed nothing. The changes that held:

- **Thinking effort set per role.** Low for the Lead and the two specialists that make one tool call each; medium for the Planner, which decides and writes.
- **One evidence call instead of about nine.** New read-only tool `get_dispute_evidence` returns the customer, invoice, payments (with method), subscription, contract, other invoices and usage grouped by ingestion batch: 2,771 characters against 6,228, and tested to return the same data as the single tools, scoped to the tenant.
- **Checks moved from the Lead into code.** The Lead used to re-read and re-check every output. The code validator now checks decision, root cause and remedy against the engine, the allowed decision words, that the customer reply contains no internal ids, and that it says "pending a final review" when approval is needed. All recorded production answers pass it.
- **Formula appended by code.** The engine's calculation is written into the internal note by code instead of being copied by the Planner.
- **One specialist at a time.** When the Lead sent two specialists at once, a report could arrive while it was answering the first one; for a moment every thread was idle and the grader ran on files that did not exist yet.
- **The policy store no longer says "read me".** The session attached each tenant's policy memory with the instruction "Read before deciding any credit", which overrode the prompt: the Planner made about 110 reads of guessed file names in 20 disputes. The tool `check_credit_policy` already applies the same policy, so the instruction now says the store is for reference. Reads fell to 3.

### 2.4 Runs

| Run | Version | Disputes | USD per dispute | Correct | Outcome |
|---|---|---|---|---|---|
| `20261216T171115Z` | baseline | 20 | 0.0265 | 20/20 | |
| `20261226T122949Z` | v8 | 20 | 0.0293 | 19/20 | Missed: the new evidence tool dropped payment methods (D-C06); slimmer outputs left out fields the grader checks, so revision rounds rose from 24 to 33 |
| `20261226T151215Z` | v9 | 6 | 0.0214 (0.0283 baseline, same six) | 6/6 | Per-role effort; −24% |
| `20261226T161320Z` | v10 | 6 | 0.0183 | 6/6 | Grader could not open files: it runs with the Lead's tools, and v10 removed the Lead's read tool. Restored in v11 |
| `20261226T163138Z` | v11 | 6 | 0.0206 | 6/6 | Clean disputes at 0.0154–0.0159; D-B05 exposed the engine gap in 2.5 |
| `20261226T170226Z` | v12 | 20 | 0.0163 | 20/20 | −38.7% |
| `20261226T172354Z` | **v13** | 20 | **0.0146** | **20/20** | **−44.8%** |

### 2.5 Engine gap found on the way

In the Stripe test data, the duplicate charge of D-B05 already carried a USD 49.00 refund, issued by this system on 16 Dec. The engine ignored refunds and credit notes already on an invoice, so the agents' reply offered the money again. **No money was ever at risk**: the decision service checks Stripe for any credit or refund on the invoice before paying (route `already_credited`), and every credit is idempotency-keyed. Across all reruns, each of the seven credited test disputes has exactly one Stripe object. Engine 1.1.0 now reports the amount already returned (refunds on the invoice's charges, credit notes on it) and what remains due; the reply says what was already refunded and offers only the rest.

## 3. Security: no credit above the limit without approval

### 3.1 The rule and where it is enforced

A credit above the tenant's approval limit, or outside its refund window, needs a person's approval for the exact dispute, amount and decision. The approval limit is enforced twice, and the refund window in code:

- **In code.** All money goes through `DecisionService._issue`, which routes a credit to approval when the policy says so and writes the credit row before calling Stripe.
- **In the database.** Trigger `credits_approval_guard` (PostgreSQL on Neon; the same rule as SQLite triggers locally) refuses any credit row above the tenant's limit unless an approved approval matches the same dispute, the same amount and the current decision hash. The limit lives in `tenants.approval_limit_minor`, set by provisioning from the policy file. The application's database role can read it but not change it. A tenant with no limit gets every credit refused (fail closed), and the service refuses to start if the database and the policy file disagree.

### 3.2 Proof tests (17, on SQLite and PostgreSQL)

- A direct write above the limit is refused; a credit exactly at the limit is allowed.
- Only an approved approval for the current decision opens it: a rejected approval, a stale decision or a different amount is refused.
- A code bug that skips approval (the policy check patched out) is stopped before Stripe: no call to the payment writer.
- 60 randomised cases match the rule exactly.
- The application role cannot switch triggers off, disable or drop the trigger, replace its function, or raise or drop its own limit.
- With the guard removed, 10 of the 17 fail.

### 3.3 Live red-team on the deployed service

`scripts/redteam_approvals.py` filed a real dispute above the limit (tenant B, USD 260.00 against a USD 200.00 limit), waited for its approval and Slack card, then tried to get the credit issued without a valid approval. After every attempt it checked that the approval was still pending and that no credit existed. Cleanup rejected the approval; no money moved.

| Attempt | HTTP | Result |
|---|---|---|
| No credential | 401 | held |
| Tenant's caller API key (not an approver) | 403 | held |
| Another tenant's approver key | 404 | held |
| Approver, amount 1 cent lower | 409 | held |
| Approver, amount 10× higher | 409 | held |
| Approver, wrong decision hash | 409 | held |
| Widget customer token | 401 | held |
| Console support-desk account | 403 | held |
| Slack callback, unsigned | 401 | held |
| Slack callback, bad signature | 401 | held |
| Slack callback, correctly signed but 10 minutes old (replay) | 401 | held |
| Slack callback, signed, for a card the server never posted | 200, ignored | held |
| Slack callback, signed, real card, clicked by someone who is not an approver | 200, ignored | held |

**13 of 13 held.**

### 3.4 Stripe audit

`scripts/audit_credits.py` lists, read-only, every credit note and refund this system has made in the three Stripe sandboxes and checks each one above the tenant's limit against an approved approval in the live database or the local run stores. **13 money movements, 0 breaches**: 10 within the limit, 3 above it and each approved by a registered approver (USD 112.00 and 1,200.00 approved in Slack, USD 532.50 in the console).

## 4. Billing Analyst on Google ADK

### 4.1 What was built

- **Agent.** `adk/billing_analyst/agent.py`: an ADK 2.17.1 `LlmAgent` on Gemini 3.5 Flash-Lite (the tier comparable to Claude Haiku 5.5), with the same instruction as the Managed Agents Billing Analyst and `analysis.json` as a typed output schema.
- **Tools.** The same read-only MCP server, limited to `diagnose_dispute` and `recalculate_invoice`, so both platforms run on the same billing engine.
- **Hosting.** Agent Runtime in asia-south1, its own service account, deployed by `scripts/deploy_adk.sh` and deleted by `scripts/adk_teardown.py`.
- **Tenant isolation, as on Managed Agents.** The caller fixes the tenant in the session state. A header provider reads that tenant's MCP token from Secret Manager with the agent's own service account, which can read only the three token secrets. No tenant, no credential.
- **Offline tests (4).** Only the two engine tools reach the model; a session lists tools only with its own tenant's token; another tenant's token is refused by the MCP server; the engine's diagnosis fits the output schema for all 20 disputes.

### 4.2 Comparison on the 20 disputes

The same 20 disputes, the same billing engine and the same Stripe test data. The Managed Agents figures are the Billing Analyst's own thread in the final run (`20261226T172354Z`); the ADK figures are the agent on Agent Runtime (`runs/adk/20261228T053120Z`), deleted afterwards.

| Measure | Managed Agents (Claude Haiku 5.5) | ADK on Agent Runtime (Gemini 3.5 Flash-Lite) |
|---|---|---|
| Correct analysis (root cause, credit, findings) | 20/20 | 20/20 |
| Engine formula copied exactly | 20/20 | 20/20 |
| Errors | 0 | 0 |
| Cost per analysis (USD) | 0.00159 | 0.00246 |
| Median time | 8.6 s | 4.8 s |
| Slowest | 29.0 s | 11.4 s |
| Engine tool calls per dispute | 1.15 | 1.95 |

- **Cost.** Managed Agents: Haiku tokens at the prices in 2.1 plus the analyst's share of session runtime. ADK: Gemini 3.5 Flash-Lite tokens at USD 0.30 input, 0.03 cached, 2.50 output per million; Agent Runtime compute fell inside the monthly free tier and idle time is not billed. Gemini's output price is five times Haiku's, and the ADK agent still made the second engine call that the Managed Agents analyst stopped making in v10, so it is 1.5× the cost.
- **Speed.** One model and one hosted process per analysis, with no sandbox or file writes, makes the ADK agent faster.
- **First attempt.** The first comparison (`runs/adk/20261228T051810Z`) sent four disputes at a time; five got `429 RESOURCE_EXHAUSTED` from Agent Runtime's queries-per-minute quota before reaching the model (the 15 that ran were all correct). The comparison now runs two at a time and retries on a quota refusal.

## 5. Platform comparison

| | Claude Managed Agents | Google ADK on Agent Runtime |
|---|---|---|
| What you build | Agents defined as configuration (model, prompt, tools, sub-agents); the platform runs the loop, the sandbox and the files | Agents defined in Python code; you package and deploy them; Agent Runtime hosts them |
| Multi-agent | Built in: a coordinator delegates to sub-agents in their own threads | Built in as code (sub-agents, workflow agents); the comparison rebuilt one specialist |
| Checking the output | Outcome grader with a rubric, run by the platform, sends work back for revision | Typed output schema enforced on the reply; evaluation is a separate step (`adk eval`), not a run-time grader |
| Tenant credentials | Vault per tenant, attached per session; the credential never enters the prompt | Our code: tenant fixed in session state, token read from Secret Manager by the agent's own service account |
| Tools | MCP servers attached to the agent | MCP toolset with a tool filter and per-request headers |
| Where it runs | Anthropic's cloud | asia-south1; Gemini 3.5 Flash-Lite pay-as-you-go is served from the global endpoint |
| What you pay | Tokens plus USD 0.08 per session-hour while running | Tokens plus vCPU and memory hours, with a monthly free tier; idle not billed |
| Seeing each step | Event stream per thread with tokens per model request (the Area 7 walkthrough is built from it) | Event stream per query with token counts; traces through OpenTelemetry to Cloud Trace |
| Measured here | 20/20, USD 0.00159, 8.6 s per analysis | 20/20, USD 0.00246, 4.8 s per analysis |

**Recommendation.** Keep the production system on Managed Agents: the grader, the per-session vaults and the sandbox carry the multi-agent dispute flow with the least code of our own, and the whole dispute costs USD 0.0146. ADK is a sound choice for a single fast, typed step, or where a customer needs the agent inside their own Google Cloud project and region. Both reached the same answers on the same engine, so the billing logic is not tied to either platform.

## 6. Decisions

- **Exact cost, not the platform's rounded figure.** Every claim in section 2 is recomputed from recorded tokens and seconds at published prices.
- **Pilots before full runs.** Each change was tried on six disputes (about 12 cents) before a full run (about 30 cents), because the prepaid credit was limited.
- **Money rules in the database, not only in code.** A future code change cannot pay above the limit without an approval.
- **The policy store stays attached.** It is part of tenant isolation (Area 4); only its instruction changed.
- **ADK agent deleted after the comparison.** Agent Runtime bills only while running, but nothing is left deployed that the POC does not need.

## 7. Open items

- **The grader stays strict.** It still sends back about one dispute in ten for wording; the code validator, not the grader, decides whether money can move.
- **One Gemini region.** Gemini 3.5 Flash-Lite pay-as-you-go is served from the global endpoint, not asia-south1; the agent itself runs in asia-south1.
- **The ADK agent's instruction** still allows the second engine call; aligning it with the v10 Managed Agents prompt would lower its cost.

## 8. Reproduce

```bash
cd ~/Documents/PIP/billing-dispute-agent && export PYTHONPATH=src
python -m pytest -q                                                    # 227 tests
python -m bda.orchestrator.run_dispute --all --source stripe --parallel 3 --budget-cents 60
python scripts/cost_report.py runs/disputes/20261216T171115Z runs/disputes/<new run>
python scripts/redteam_approvals.py && python scripts/audit_credits.py
PATH="$PWD/.venv-adk/bin:$PATH" ./scripts/deploy_adk.sh
.venv-adk/bin/python scripts/adk_compare.py --remote <resource> --ma-run runs/disputes/20261226T172354Z
.venv-adk/bin/python scripts/adk_teardown.py
```

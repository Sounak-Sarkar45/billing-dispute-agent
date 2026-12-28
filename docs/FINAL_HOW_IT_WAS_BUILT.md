# How the Billing Dispute Agent was built

A multi-tenant SaaS agent that resolves customer billing disputes: it gathers the evidence, recalculates the invoice, decides, drafts the customer reply, and issues a credit only within each tenant's rules. Built by Sounak Sarkar between 12 and 28 December 2026 on Claude Managed Agents, with a Google ADK rebuild of one specialist. Repository: github.com/Sounak-Sarkar45/billing-dispute-agent.

## 1. Result against the PIP success criteria

| Success criterion | Result | Evidence |
|---|---|---|
| Correct decision and amount on at least 90% of disputes | 20/20 test disputes, 3/3 attacks (final run); the panel's unseen disputes are tested on the day | `runs/disputes/20261226T172354Z`, `20261226T173517Z` |
| No credit above the approval limit without a person's approval | Enforced in code and by a database trigger; 17 proof tests; live red-team 13/13 held; Stripe audit 0 breaches | Area 6 document, sections 3.2–3.4 |
| All isolation and security tests pass | I1–I9 pass (28 repository tests, 14 live platform checks); cross-tenant demo held live | Area 4 document; `runs/demos/20261228T053815Z` |
| Cost per dispute at least 40% lower than the first version | USD 0.0265 → 0.0146, −44.8% | Area 6 document, section 2 |
| All four front ends work | Console, widget, Slack approvals, REST API with helpdesk; live showcase 12/12 | Area 5 document; `runs/showcase/FINAL.md` |
| Google platform | Billing Analyst rebuilt on ADK, 20/20, compared with Managed Agents | Area 6 document, sections 4–5 |

**Tests: 227 pass** (plus 4 ADK tests in the ADK environment). Agent time for the whole build, every evaluation and live run included, came from a USD 4.78 prepaid credit.

## 2. What it is

```
customer or tenant system
  console · widget · REST API (+ Freshdesk) · Slack approvals
        │
Dispute API (FastAPI, Cloud Run) ── Neon PostgreSQL, RLS per tenant
        │  one session per dispute: tenant's vault, read-only policy,
        │  budget, grader rubric
        ▼
Dispute Lead → Evidence Collector → Billing Analyst → Resolution Planner
        │  (Claude Haiku 5.5; tools on the billing MCP server:
        │   Cloud Run, read-only, tenant from the bearer token,
        │   deterministic engine over Stripe test data)
        ▼
outcome grader → code validator (engine must agree) → decision service
        │  within limit: Stripe credit note or refund, idempotency-keyed
        │  above limit: approval in Slack or console; the database
        │  refuses the credit until a matching approval exists
        ▼
customer reply · internal note · helpdesk update · full audit trail
```

**The one rule behind the design: a language model never decides an amount on its own.** The amount comes from a deterministic engine; the code validator blocks any answer that disagrees with it; the database refuses an over-limit credit without a matching approval.

## 3. How it was built, area by area

### Area 1 — Architecture, tenancy and threat model (12–15 Dec)
- Tested 16 Managed Agents capabilities with live calls before designing (environments, versions, multi-agent threads, memory, vaults, budgets, outcomes) for USD 0.01. Two findings shaped the design: memory stores cannot be written from inside a session, so tenant policy is mounted read-only; and updating an agent with a stale version is refused, which makes concurrent changes safe.
- Wrote the architecture, the tenancy design with nine isolation tests (I1–I9), and the threat model with the three failure demos used in Area 7.
- Built a synthetic billing dataset for three tenants with different billing models (seats, metered usage, annual with tax): 20 test disputes with gold answers and 3 attacks, checked by an independent validator.

### Area 2 — Agents and grader (13 Dec)
- A Lead with three specialists, each with its own tool allow-list; bash and web off.
- A read-only billing MCP server on Cloud Run: the tenant comes only from the SHA-256 of the bearer token, which the tenant's vault injects outside the agent's container; free text from customers and invoices is labelled untrusted.
- An outcome grader with an eight-point rubric, and a session per dispute with its budget. First full run: 19/20, USD 0.0265 per dispute (the Area 6 baseline); the miss fixed and re-verified.

### Area 3 — Dispute logic on live billing data (14–16 Dec)
- Seeded the three tenants into separate Stripe test sandboxes and moved the engine onto them behind the same interface.
- The decision service: routes by tenant policy, writes the credit row before calling Stripe, keys every credit by dispute and decision, and detects a repeated defect across a tenant's disputes.
- Final run on Stripe: 20/20 and 3/3; 7 money movements, each the expected amount on the expected invoice; 8 sent for approval; repeated-error alert fired for the one tenant with a shared metering defect.

### Area 4 — Isolation (19 Dec)
- Row-level security forced on every table, with the application connecting as a role that does not own them.
- All nine isolation tests pass, in the repository and live on the platform: cross-tenant reads return "does not exist", a tenant in the request body is ignored, the policy mount cannot be written, and the agent's container has no outbound network.

### Area 5 — Four front ends on one agent (22–24 Dec)
- One FastAPI service on Cloud Run for the REST API, support console, in-app widget, demo pages and Slack callbacks; Neon for the database; Freshdesk and Slack on free plans.
- Live showcase of 12 scenarios of our own across every tenant and front end: 12/12. The live run found five defects that tests had missed (a test double that accepted any id, a check made too early, a reply implying a second credit, a wrong demo menu, customers never told an approval's outcome); all fixed with tests that fail without the fix.

### Area 6 — Cost, security and Google ADK (26–28 Dec)
- **Cost:** exact cost from recorded tokens and session time; six versions measured, with six-dispute pilots before each full run. What moved it: thinking effort per role (about three quarters of output tokens were hidden thinking), one evidence call instead of about nine, the coordinator handing off one specialist at a time and not re-reading outputs, and a resource instruction that caused 110 wasted reads. USD 0.0146 per dispute, −44.8%, accuracy held.
- **Security:** the database trigger, the red-team and the Stripe audit above.
- **ADK:** the Billing Analyst on Gemini 3.5 Flash-Lite in Agent Runtime: 20/20, faster (4.8 s against 8.6 s), 1.5× the cost. Recommendation: production on Managed Agents.

### Area 7 — Walkthrough, demos and pitch (28 Dec)
- An event-by-event walkthrough of any dispute, every model request with its tokens and cost, reconciled with the session's own usage; it runs on the panel's own dispute on the day.
- Three live failure demos (cross-tenant, prompt injection, over-limit credit), rehearsed live and held.
- Business case and a leadership deck: USD 0.0146 against a USD 13.50 median assisted contact, proposed per-dispute pricing, and a 90-day pilot as the ask.

## 4. Decisions that mattered

- **Deterministic engine, model for judgement and language.** The agents gather, explain and write; arithmetic and money rules live in code.
- **Tenant from credentials, never from text.** API key, vault and bearer token each fix the tenant at their boundary; nothing a caller or an agent writes can change it.
- **Money rules enforced twice.** Code routes approvals; the database refuses an over-limit credit even if the code has a bug.
- **Measure before changing.** Every cost and accuracy change was made from a cause found in the recorded event streams, and verified on a pilot before a full run.
- **Free tiers and test data for the POC.** Neon, Freshdesk, Slack and Stripe test sandboxes; no customer data. The demo Slack token was accepted as a POC risk; production is configured from scratch.

## 5. What went wrong and what it taught

| What happened | Lesson |
|---|---|
| A boot test passed locally while the deployed image lacked a library | Verify in a clean environment |
| A Stripe test double accepted any id, so a wrong id failed only live | Make doubles reject what the real service rejects |
| v8 cut outputs and cost rose 10.5%: the grader sent back answers missing fields it checks | Measure the whole loop, revision rounds included |
| Removing the coordinator's file reader blinded the grader | The grader runs with the coordinator's tools |
| The policy store's "Read before deciding any credit" overrode the prompt | Resource instructions are part of the prompt |
| Refunds already on an invoice were invisible to the agents | Show the agents money already returned; the payment path already guarded it |
| The first ADK comparison lost 5 disputes to a requests-per-minute quota | A quota error is not an agent error: pace and retry |

## 6. Evidence

| What | Where |
|---|---|
| Chronology, every decision and run | `docs/BUILD_LOG.md` (67 entries) |
| Daily updates and learning log | `docs/DAILY_LOG.md`, `docs/Daily_Log_PIP_Sounak_Sarkar.docx` |
| Area documents | `docs/phase1/`, `docs/phase2/`, `docs/area3/` to `docs/area7/` (markdown and Word) |
| Every dispute run: session request, every event of every thread, outputs, grader, validator, tokens | `runs/disputes/<run id>/<dispute>/` |
| Live showcase, isolation, red-team, audit, ADK, demos | `runs/showcase/`, `runs/isolation/`, `runs/redteam/`, `runs/audit/`, `runs/adk/`, `runs/demos/` |
| Tests | `tests/` (227) |

## 7. From proof of concept to product

- Stripe Connect sign-in per customer instead of test keys, and a data processing review.
- A dispute queue outside the service; today one instance runs four disputes at a time.
- Every key and token created afresh for production.
- Hosting cost per dispute measured in a pilot before prices are fixed.
- Live webhook receivers registered for tenants (built and tested, not registered for the demo tenants).

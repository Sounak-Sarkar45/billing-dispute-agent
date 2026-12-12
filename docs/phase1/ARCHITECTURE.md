# Architecture — Multi-tenant SaaS Billing Dispute Agent

Status: Phase 1 design for mentor approval · 2026-12-12
Companion documents: [TENANCY.md](TENANCY.md), [THREAT_MODEL.md](THREAT_MODEL.md), [PLATFORM_VERIFICATION.md](PLATFORM_VERIFICATION.md)

## 1. Problem

A SaaS company's customer disputes a charge. The system must collect the invoice, usage, plan, contract terms and payments; recalculate the charge in code; identify the root cause (proration, double charge, plan-change timing, tax, metering); classify the dispute as valid, invalid or partly valid; propose a credit within the tenant's refund policy; draft the customer reply and internal note; route any credit above the tenant's approval limit to a person; and alert finance and engineering when the same billing error repeats across disputes. It serves several SaaS tenants from one deployment with strict isolation.

## 2. Design principles

| # | Principle | Consequence |
|---|---|---|
| P1 | Money math is deterministic | Recalculation and root-cause rules run in a versioned Python engine exposed as tools; the model never computes amounts. |
| P2 | Money never moves inside the agent | The agent *proposes* a credit. The backend validates it in code and issues it, or routes it for approval. No agent tool can create a credit. |
| P3 | Tenant identity is resolved server-side | Every tenant resource (vault, memory store, Stripe key, policy) is looked up from the authenticated caller, never taken from a prompt, tool argument or request body. |
| P4 | Least privilege at every layer | Read-only Stripe restricted keys for the agent path; write key held only by the backend credit service; container has no internet egress. |
| P5 | Every run is bounded and traced | Session budget, outcome iteration cap, per-step token logging, immutable audit log. |
| P6 | One agent, many front ends | Console, widget, Slack/Teams and REST all call the same Dispute API, which owns sessions. |

## 3. System context

```mermaid
flowchart LR
  subgraph Clients
    C1[Support console<br/>React]
    C2[In-app dispute widget]
    C3[Slack / Teams approvals]
    C4[Helpdesk via REST + webhooks]
  end
  subgraph GCP["GCP project · asia-south1"]
    API[Dispute API<br/>FastAPI · Cloud Run]
    CREDIT[Credit service<br/>inside Dispute API]
    MCP[Billing MCP server<br/>Cloud Run · read-only]
    DB[(Cloud SQL Postgres<br/>tenants · disputes · audit)]
    SM[(Secret Manager)]
  end
  subgraph Anthropic["Claude Managed Agents"]
    SES[Session per dispute<br/>Lead + 3 specialists + grader]
    VLT[(Vault per tenant)]
    MEM[(Memory store per tenant)]
  end
  subgraph Stripe["Stripe · sandbox per tenant"]
    SA[tenant-a]
    SB[tenant-b]
    SC[tenant-c]
  end
  C1 & C2 & C3 & C4 --> API
  API -- create session, stream events --> SES
  API -- provision --> VLT & MEM
  SES -- MCP over HTTPS, bearer from vault --> MCP
  MCP -- rk_test read-only --> SA & SB & SC
  CREDIT -- credit note, write key --> SA & SB & SC
  API --- DB
  API & MCP --- SM
  Anthropic -. webhooks .-> API
```

## 4. Components

### 4.1 Dispute API (FastAPI, Cloud Run, min instances 0)
- **Auth & tenant resolution**: maps the caller's credential to `tenant_id` and loads the tenant record (see TENANCY.md).
- **Session orchestrator**: one Managed Agents session per dispute, created with the tenant's `vault_ids`, memory store (`read_only`), a budget, metadata `{tenant_id, dispute_id}`, and `initial_events` = dispute brief (`user.message`) + `user.define_outcome` (rubric).
- **Event consumer**: streams session events (list-backfill + dedupe on reconnect), persists them to `audit_events`, and records tokens per model request for the cost ledger.
- **Decision validator** (deterministic): after the outcome is `satisfied`, re-runs the billing engine on the cited evidence and checks the proposed resolution against tenant policy. A mismatch is a hard failure, never a silent fix.
- **Credit service**: issues a Stripe credit note with the tenant's write key when the amount is within the approval limit; otherwise creates an approval request and waits. Idempotency key per dispute.
- **Webhook receiver**: Anthropic webhooks (HMAC-verified, deduped on `event.id`), Slack interactivity (signature-verified), outbound webhooks to the helpdesk.
- **Repeated-error detector**: SQL over decided disputes (same root cause and same price/meter within a window) raises an alert; the nightly deployment writes the narrative digest.

### 4.2 Billing MCP server (Streamable HTTP, Cloud Run)
Read-only tools. Each request's bearer token identifies exactly one tenant; the server uses that tenant's restricted Stripe key. Responses are compact JSON with card data reduced to brand + last 4.

| Tool | Returns |
|---|---|
| `get_customer`, `get_subscription`, `get_plan` | Customer, subscription items and schedule, price definitions |
| `list_invoices`, `get_invoice` | Invoice header and lines, proration flags, tax lines |
| `get_usage` | Metered usage records for a period |
| `list_payments` | Charges / payment intents, refunds, credit notes |
| `get_contract_terms` | Tenant-defined contract terms for the customer |
| `recalculate_invoice` | Engine output: expected lines and totals, with formula and inputs |
| `diagnose_dispute` | Rule hits: root cause, affected lines, expected vs billed delta |

### 4.3 Billing engine (Python package, shared by MCP server and validator)
Pure functions over Stripe objects: daily proration, plan-change timing, duplicate-charge detection, tax recomputation, metered-usage reconciliation. `Decimal` with `ROUND_HALF_UP`, currency minor units, golden tests per root cause.

### 4.4 Managed Agents layer

```mermaid
flowchart TB
  L[Dispute Lead · coordinator<br/>plans, delegates, assembles resolution]
  E[Evidence Collector<br/>MCP read tools → evidence.json]
  A[Billing Analyst<br/>recalculate + diagnose → analysis.json]
  R[Resolution Planner<br/>policy → resolution.json, reply, note]
  G[[Outcome grader<br/>independent context, rubric]]
  L -- task + paths --> E
  L -- task + paths --> A
  L -- task + paths --> R
  E & A & R -- shared container files --> L
  L --> G
  G -- needs_revision / satisfied --> L
```

| Role | Tools | Writes |
|---|---|---|
| Dispute Lead | `read`, delegation | `/mnt/session/outputs/resolution.json`, `customer_reply.md`, `internal_note.md` |
| Evidence Collector | MCP read tools, `write` | `/mnt/session/work/evidence.json` |
| Billing Analyst | `recalculate_invoice`, `diagnose_dispute`, `read`, `write` | `/mnt/session/work/analysis.json` |
| Resolution Planner | `read`, `write`, policy memory mount | `/mnt/session/work/resolution_draft.json`, drafts |

Configuration decisions:
- **Roster**: three specialists pinned by `{id, version}`; `inline_agents` disabled; dynamic workflows disabled (one dispute is a small, fixed pipeline; workflows add cost without benefit).
- **Grader**: Managed Agents Outcomes with a per-criterion rubric (evidence cited by Stripe object id, amounts equal engine output, credit within policy, correct routing flag, reply consistent with decision); `max_iterations: 2`. The deterministic validator (4.1) runs after it, so correctness never rests on a model alone.
- **Environment**: one `cloud` environment, `networking: limited`, `allow_mcp_servers: true`, no other hosts, no package managers; web tools disabled.
- **Permissions**: MCP toolset on `always_allow` for the read-only tools (no side effects); no write tools exist on the agent path.
- **Models**: all roles on `claude-haiku-5-5` during the build. Model per role is set in Phase 6 by measured accuracy and cost on the 20-dispute set.
- **Budget**: per-session cap (initially 25 cents), raised only by an explicit backend decision.

### 4.5 Data stores
- **Postgres**: `tenants`, `disputes`, `decisions`, `approvals`, `credits`, `alerts`, `audit_events`, `cost_ledger`.
- **Secret Manager**: Anthropic key, per-tenant Stripe read and write keys, per-tenant MCP bearer tokens (the MCP server stores only their hashes in Postgres).
- **Anthropic**: vault and memory store per tenant; session event history.

## 5. Dispute lifecycle

```mermaid
sequenceDiagram
  autonumber
  participant FE as Front end
  participant API as Dispute API
  participant MA as Managed Agents session
  participant MCP as Billing MCP
  participant ST as Stripe (tenant sandbox)
  participant H as Approver (Slack)
  FE->>API: POST /disputes (authenticated)
  API->>API: resolve tenant → vault, memory store, policy
  API->>MA: sessions.create(budget, vault, memory read_only, brief + define_outcome)
  MA->>MCP: get_invoice / get_usage / ... (tenant bearer)
  MCP->>ST: read with tenant rk_test key
  MA->>MCP: recalculate_invoice / diagnose_dispute
  MA->>MA: grader: needs_revision → revise → satisfied
  MA-->>API: idle + resolution.json in outputs
  API->>API: validator: engine re-run + policy check
  alt credit ≤ approval limit
    API->>ST: create credit note (write key, idempotent)
  else credit > approval limit
    API->>H: approval request
    H->>API: approve / reject (verified)
    API->>ST: create credit note on approve
  end
  API-->>FE: decision, reply draft, internal note
  API->>API: repeated-error detector → alert finance + engineering
```

## 6. Scheduling and events
- **Nightly digest**: one Managed Agents deployment per tenant (cron `30 1 * * *`, Asia/Kolkata), with its own budget, summarising the day's alerts for finance and engineering. Detection itself is SQL, not model judgement.
- **Webhooks**: `session.status_idled`, `session.outcome_evaluation_ended`, `vault_credential.refresh_failed` drive backend state; the stream is used for live UI only.
- **Archive semantics**: deployments report `status: active` after archive; the backend treats `archived_at != null` as terminal (verified V16).

## 7. Cost design
| Lever | Mechanism |
|---|---|
| No model arithmetic | Engine tools return computed amounts |
| Small, cached prompts | Stable system prompts; automatic prompt caching (V14: 157k cache-read vs 50 uncached input tokens) |
| Compact tool output | MCP returns only fields the agents use |
| Model per role | Haiku 5.5 baseline; upgrade a role only where measured accuracy requires it |
| Bounded loops | `max_iterations: 2`, no dynamic workflows, per-session budget |
| Scale to zero | Cloud Run min 0; Cloud SQL smallest tier, stopped when idle |

The cost of the first end-to-end version is recorded in `runs/cost_ledger.csv` as the baseline for the Phase 6 target (≥40% lower).

## 8. Google Gemini Enterprise Agent Platform track (Phase 6)
The Billing Analyst is rebuilt with **ADK 2.16.1** and deployed to **Agent Runtime** (`adk deploy agent_engine`), using `VertexAiSessionService` for sessions and `VertexAiMemoryBankService` for memory, with an **Agent Identity** (per-agent IAM principal) granted only Secret Manager access to the tenant read keys. It is exposed over **A2A** (`A2aAgentExecutor`) and called by the Dispute API through the same `analysis.json` contract, so both implementations are measured on the same 20 disputes for accuracy, latency, cost, isolation and observability. Agent Gateway with Model Armor is evaluated as the Google-side control for prompt injection and tool access.

## 9. Open items (verified in the phase that needs them)
| Item | Phase |
|---|---|
| Agent Runtime, Memory Bank and Agent Identity availability in `asia-south1` | 6 |
| Whether agent writes to a `read_write` memory mount are permitted under the sandbox rule (V6) | 3 |
| Per-role model choice and session budget value | 6 |

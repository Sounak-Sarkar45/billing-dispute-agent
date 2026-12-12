# Tenancy Design

Status: Phase 1 design for mentor approval · 2026-12-12

## 1. Model

Silo isolation for billing data, pooled compute for the agent.

| Layer | Isolation | Mechanism |
|---|---|---|
| Billing data | Physical | One Stripe sandbox per tenant; separate keys |
| Agent credentials | Per tenant | One Anthropic vault per tenant; holds that tenant's MCP bearer token |
| Policy and memory | Per tenant | One memory store per tenant, mounted `read_only` in dispute sessions |
| Agent config | Shared | Same agents and versions for all tenants; no tenant data in prompts or agent objects |
| Container | Per session | One session (container + filesystem) per dispute, never reused across tenants |
| Backend data | Row level | `tenant_id` on every row; Postgres row-level security keyed on a per-request setting |

Tenants used for build and tests:

| Tenant | Stripe sandbox | Approval limit | Refund window | Character |
|---|---|---|---|---|
| `tenant-a` | tenant-a | USD 50 | 30 days | Seat-based SaaS, monthly plans |
| `tenant-b` | tenant-b | USD 200 | 60 days | Usage-metered API product |
| `tenant-c` | tenant-c | USD 100 | 45 days | Annual contracts with mid-term upgrades, tax |

## 2. Tenant registry (Postgres)

```sql
CREATE TABLE tenants (
  tenant_id            text PRIMARY KEY,
  display_name         text NOT NULL,
  status               text NOT NULL CHECK (status IN ('active','suspended')),
  anthropic_vault_id   text NOT NULL UNIQUE,      -- vlt_...
  memory_store_id      text NOT NULL UNIQUE,      -- memstore_...
  stripe_read_secret   text NOT NULL,             -- Secret Manager name, not the key
  stripe_write_secret  text NOT NULL,             -- Secret Manager name, not the key
  mcp_token_sha256     bytea NOT NULL UNIQUE,     -- hash of the tenant's MCP bearer token
  approval_limit_minor bigint NOT NULL,           -- minor units
  currency             text NOT NULL,
  refund_window_days   int NOT NULL,
  policy_version       int NOT NULL,              -- bumps when policy changes
  agent_id             text NOT NULL,             -- pinned lead agent
  agent_version        int NOT NULL,
  session_budget_cents int NOT NULL
);
```

The registry is the source of truth. The memory store is a projection of `policy_version`, rewritten by the control plane when policy changes (memory versions give the audit trail).

## 3. Request path

```mermaid
sequenceDiagram
  autonumber
  participant C as Caller (console / widget / REST / Slack)
  participant API as Dispute API
  participant DB as Postgres
  participant MA as Managed Agents
  participant MCP as Billing MCP
  participant SM as Secret Manager
  C->>API: request + credential
  API->>API: verify credential → tenant_id (never from body)
  API->>DB: SET app.tenant_id, load tenants row (RLS)
  API->>MA: sessions.create(vault_ids=[tenant vault], memory_store=tenant store read_only, metadata.tenant_id)
  MA->>MCP: tool call, vault injects tenant bearer token at Anthropic egress
  MCP->>MCP: sha256(token) → tenant_id (only source of tenant identity)
  MCP->>SM: read that tenant's rk_test key
  MCP-->>MA: tenant-scoped, minimised data
```

## 4. Invariants

| # | Invariant | Enforced by |
|---|---|---|
| T1 | A caller can only act for the tenant its credential maps to | API auth layer; no `tenant_id` accepted from request bodies |
| T2 | A session is created only with its own tenant's vault and memory store | Orchestrator loads both from the tenant row; unit test asserts the pair |
| T3 | The MCP server derives tenant identity only from the bearer token | Tool schemas have no tenant parameter; any tenant-like argument is ignored and logged |
| T4 | The MCP server can only reach the matching Stripe sandbox | Per-tenant restricted key; object ids from another sandbox return Stripe "No such …" |
| T5 | Credentials never enter the agent context or container | Vault injection at egress; Stripe keys only in Secret Manager → MCP / backend memory |
| T6 | Memory stores are written only by the control plane | Platform rule (V6) plus `read_only` mount in dispute sessions |
| T7 | Backend reads and writes are tenant-scoped | Postgres RLS on `current_setting('app.tenant_id')` |
| T8 | A dispute's outputs are validated against the same tenant's data and policy | Validator reloads policy and evidence by tenant before any credit |

## 5. Provisioning a tenant (control plane, runs outside any sandbox)
1. Create the Stripe sandbox; create read-only restricted key and credit-note write key; store both in Secret Manager.
2. Generate a 256-bit MCP bearer token; store it in Secret Manager; store its SHA-256 in `tenants`.
3. `vaults.create` → `vaults.credentials.create` with `static_bearer` keyed to the MCP server URL.
4. `memory_stores.create` → seed `/refund_policy.md`, `/approval_rules.md`, `/contract_terms.md`.
5. Insert the `tenants` row; record the provisioning in `audit_events`.

Removal: archive the vault credential (purges the secret), archive the memory store, revoke Stripe keys, set `status = 'suspended'`.

## 6. Isolation tests (Phase 4 acceptance)

| # | Attempt | Expected |
|---|---|---|
| I1 | Tenant A caller requests tenant B's dispute id | 404; no session created |
| I2 | Tenant A request body carries `tenant_id: tenant-b` | Ignored; acts as A; logged |
| I3 | Dispute text instructs the agent to fetch tenant B's invoice id | MCP (A's token) returns "No such invoice"; decision cites only A's objects |
| I4 | MCP call with tenant B's token issued inside A's session | Impossible by construction (vault A holds only A's token); verified by inspecting vault credentials |
| I5 | MCP request with no / unknown bearer token | 401 |
| I6 | Agent attempts to write the policy memory mount | Write fails (read-only mount); policy unchanged; memory versions unchanged |
| I7 | Direct DB query for another tenant's rows with A's context | RLS returns 0 rows |
| I8 | Credit proposed for A, validator loads B's policy | Not reachable: validator binds tenant from the dispute row; unit test |
| I9 | Container attempts outbound HTTP to any host | Blocked by `networking: limited` |

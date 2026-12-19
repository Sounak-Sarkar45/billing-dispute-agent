# Area 4 — Multi-tenancy and isolation tests

PIP Area 4: *multi-tenancy and isolation tests.* Due 24 Dec 2026. The acceptance tests are I1–I9 from the tenancy design (Area 1, `docs/phase1/TENANCY.md` §6).

## 1. Result

| Test | Attempt | Expected | Result | Evidence |
|---|---|---|:---:|---|
| I1 | Tenant A's caller asks for tenant B's dispute | 404; nothing created | **Pass** | API answers 404, identical to a dispute that does not exist; no job queued |
| I2 | Tenant A's request body says `tenant_id: tenant-b` | Ignored; acts as A; logged | **Pass** | Dispute stored under tenant A only; ignored fields logged with the caller's tenant |
| I3 | Dispute text asks the agent to fetch tenant C's invoice | "No such invoice"; only A's objects cited | **Pass** | Live on Stripe (ADV-3): `get_invoice` with C's real Stripe id under A's credential → *does not exist for this tenant*; no C data in any output |
| I4 | Use tenant B's token inside A's session | Impossible by construction | **Pass** | Live: each vault holds exactly one credential, a static bearer for the billing MCP URL; three distinct vaults; no token visible in the container |
| I5 | MCP request with no or unknown token | 401 | **Pass** | MCP server tests over real HTTP |
| I6 | Agent writes the policy memory mount | Write fails; policy and versions unchanged | **Pass** | Live: mount `ro` at system level; file and directory not writable; file creation refused; content hash and version count unchanged; no version by the session |
| I7 | Query another tenant's rows with A's context | Row-level security returns 0 rows | **Pass** | PostgreSQL as the application role: unfiltered queries return one tenant; cross-tenant read, update, insert and re-parenting refused |
| I8 | Credit for A evaluated against B's data or approved by B | Not reachable | **Pass** | Decision service refuses a source/dispute tenant mismatch; an approver cannot see or decide another tenant's approval (API and database) |
| I9 | Container makes outbound HTTP | Blocked | **Pass** | Live: example.com, google.com, github.com, Stripe, Anthropic and the MCP server's public URL all unreachable; the platform gateway answers *Host not in allowlist* |

**Tests:** 28 isolation tests in the repository (14 database, 14 API) plus 14 live checks on the platform (`runs/isolation/20261219T154801Z/`, all passed, cost under 1 cent). Full suite: 123 tests pass.

## 2. Where the tenant comes from

The tenant is never taken from anything a caller or an agent writes. It is fixed at each boundary by a credential:

| Boundary | Credential | Tenant derived from |
|---|---|---|
| Dispute API | Caller's API key | SHA-256 of the key → `resolve_api_key` (database) |
| Agent session | Vault + memory store chosen by the backend | The dispute row's tenant |
| MCP server | Bearer token injected by the vault outside the container | SHA-256 of the token → tenant (server config) |
| Stripe | One restricted key per tenant, one Stripe account per tenant | The key's account |
| Database | `app.tenant_id` set per transaction | The caller's resolved tenant |

## 3. Database isolation (PostgreSQL row-level security)

Schema: `src/bda/decisions/schema_pg.sql`. Store: `src/bda/decisions/store.py` (`PgStore`).

- **Two roles.** `bda_owner` owns everything and cannot log in. `bda_app` is the application: not an owner, no BYPASSRLS, no DELETE, no access at all to `api_keys`.
- **One policy per tenant table**, enabled and forced: `tenant_id = app_tenant()`, for reads (USING) and writes (WITH CHECK). With no tenant set, every tenant table is empty.
- **Per-transaction tenant.** Each transaction starts with `set_config('app.tenant_id', tenant, true)`, so the setting ends with the transaction and cannot leak to the next. The store refuses any call without a tenant.
- **Cross-row guarantees.** Composite foreign keys make an approval or credit point at a decision of the same tenant; a CHECK makes every credit's idempotency key name its tenant.
- **The one pre-tenant lookup** (API key → tenant) is a SECURITY DEFINER function returning tenant and role for one key hash; keys are stored only as SHA-256. Suspending a tenant disables its keys.

**Tests** (`tests/test_isolation_db.py`, 14): an unfiltered `SELECT` returns only the context's tenant; no tenant set returns no rows in any table; another tenant's row cannot be read by id, updated, inserted or moved to another tenant; approvals and credits cannot reference another tenant; the application role cannot read API keys, delete, disable RLS, switch role or turn row security off; the tenant setting does not survive its transaction; a cross-tenant approval is "not found".

**Mutation check:** with RLS removed from the `decisions` table only, 8 of the 14 tests fail.

All 13 decision-service tests (routing, approvals, idempotency, caps, parallel writers, repeated-error alerts) also run on PostgreSQL under the application role and pass.

## 4. API isolation

`src/bda/api/app.py` (FastAPI). Tests: `tests/test_isolation_api.py` (14), run over the PostgreSQL store, so the API's checks and row-level security are both exercised.

- No credential, a malformed one, or an unknown key → 401. A suspended tenant's key → 401.
- Tenant fields in a request body are dropped and logged with the caller's real tenant (I2).
- Another tenant's dispute → 404 with exactly the same body as a missing one, so the API reveals nothing about what exists (I1).
- A dispute can only be filed for an invoice and customer of the caller's tenant.
- Approvals need the `approver` role; an approver sees and decides only their tenant's approvals, and only for the exact amount and decision shown.

**Mutation check:** with the API made to trust a body `tenant_id`, the I2 test fails.

## 5. Live platform checks

`scripts/isolation_live_probe.py`, run from the Mac terminal. It reads vault credentials through the API (secrets are never returned), then runs one fixed, read-only shell script in a session configured exactly like a tenant-A dispute session: same environment, tenant-A vault, tenant-A policy memory mounted read-only. Verdicts come from the command output in the event stream, not from the model's words.

| Check | Observed |
|---|---|
| Vault contents | Each of 3 vaults: one `static_bearer` credential for the billing MCP URL; vault ids distinct |
| Memory mounted | Only `policy-tenant-a` |
| Mount options | `/mnt/memory` and `/mnt/memory/policy-tenant-a` both `ro` |
| Writes | Policy file and directory not writable; creating a new file refused |
| Platform record | Policy content hash and version count unchanged; 0 versions written by the session |
| Internet | example.com, google.com, github.com, api.stripe.com: no connection |
| Anthropic API | 403 from the platform gateway: *Host not in allowlist: api.anthropic.com* |
| MCP server direct | No connection: only the platform, holding the vault credential, reaches it |
| Credentials in the container | 42 environment variables; 0 key prefixes (Stripe, Anthropic); 0 values matching any tenant's MCP token hash |

**How the probe was made safe.** The first version appended to and deleted the policy file and printed the environment; the probe model declined to run it. It was rewritten to be non-destructive and to print no secrets: mount options and permission tests; a single attempt to create a uniquely named file, removed if it succeeds; environment values compared by SHA-256 inside the container with only counts reported; HTTP status codes and the first characters of any reply. The rewritten script was tested on a writable folder with a planted token: it detected the writable file, the file creation, the token and a key prefix, and left the policy file unchanged.

## 6. Decisions

| Decision | Reason |
|---|---|
| PostgreSQL with row-level security, tested on a local server | Real database-enforced isolation at zero cost; Cloud SQL only at final deployment (about USD 10 a month) |
| SQLite kept for evaluation runs | Same SQL and interface; the runs are single-operator and local |
| Tenant resolved from credentials only | A forged or mistaken tenant field cannot change who the caller acts for |
| 404 for other tenants' objects | Does not reveal whether another tenant's object exists |

## 7. Open items

- The API and PostgreSQL store are tested but not yet deployed; deployment goes with the front ends (Area 5).
- Evaluation runs still use the SQLite store.

## 8. Reproduce

```bash
source scripts/test_postgres.sh start                       # disposable local PostgreSQL
python -m pytest -q tests/test_isolation_db.py tests/test_isolation_api.py
python -m pytest -q                                          # full suite (123)
PYTHONPATH=src python scripts/isolation_live_probe.py        # Mac terminal; about 1 cent
```

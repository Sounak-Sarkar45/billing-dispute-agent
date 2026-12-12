# Platform Verification — Claude Managed Agents

Every platform behaviour the architecture relies on was exercised with live API calls before design. Raw request/response evidence: `runs/spikes/20261212T141536Z/` (full run) and `runs/spikes/20261212T141050Z_aborted_memory_403/` (memory-store rule).

**Run:** 2026-12-12 · model `claude-haiku-5-5` · SDK `anthropic` 2.20.0 · beta `managed-agents-2026-04-01`, `agent-memory-2026-07-22` · session cost **USD 0.01** (list), 39 s active.

| # | Capability | Test | Observed | Used in design for |
|---|---|---|---|---|
| V1 | Environment | `cloud`, `networking: limited`, nothing allowed | Created; session ran with no internet egress | Container cannot exfiltrate data |
| V2 | Agent versioning | create → update | v1 → v2, immutable | Sessions pin an exact agent version |
| V3 | Optimistic concurrency | update with stale `version` | **HTTP 409** | Safe concurrent agent edits |
| V4 | Multi-agent roster | coordinator → specialist pinned `{id, version: 2}`; workflows and inline agents disabled | 2 threads (`parent_thread_id` set on child); `agent.thread_message_sent/received` | Lead + 3 specialists, no unbounded fan-out |
| V5 | Shared filesystem | specialist wrote file, coordinator read and verified it | Worked | JSON hand-off contract between specialists |
| V6 | Memory store write from sandbox | `memory_stores.create` from a restricted-network sandbox | **HTTP 403** `permission_error` | Stores provisioned only by the backend control plane |
| V7 | Memory store write from control plane | create + seed + list versions (Mac, outside sandbox) | 1 immutable `memver_` per mutation | Policy audit trail and rollback |
| V8 | Memory mount | store attached `access: read_only` | Agent and grader both applied the seeded policy | Tenant refund policy delivered read-only |
| V9 | Vault | `vaults.create`, attached via `vault_ids` at session create | Accepted | One vault per tenant |
| V10 | Budget | `max_list_cost: 15` cents | Session reports `usage.list_cost` in cents; ended at 1 cent | Per-dispute spend cap |
| V11 | Outcome + grader | rubric with 5 criteria, `max_iterations: 2` | Iteration 0 `needs_revision` (grader caught numbers stored as strings); iteration 1 `satisfied` | Grader for evidence, amounts and limits |
| V12 | Deliverable retrieval | `files.list(scope_id=session)` | `proration.json` downloaded; values correct (15.00 / 40.00 / 25.00) | Backend reads the decision artifact |
| V13 | Streaming | stream + list backfill, dedupe by event id | 51 events, no gaps | Live console, audit log |
| V14 | Token accounting | `span.model_request_end`, `session.usage` | Per-request tokens; 157k cache-read vs 50 uncached input | Tokens per step for the walkthrough |
| V15 | Deployment (cron) | `30 1 * * *` Asia/Kolkata | `upcoming_runs_at` = 20:00Z daily (01:30 IST) | Nightly repeated-error digest |
| V16 | Deployment pause / archive | pause → archive → unpause | Pause: `status: paused`. Archive: `status` stays `active`, `archived_at` set; unpause → **HTTP 400** | Code checks `archived_at`, not `status` |

## Constraints adopted from the reference and the probe

- `vault_ids` and memory stores attach **at session create only**; `budget` is create-only (can be changed or removed later, never added).
- Delegation depth is one level; at most 25 child threads per session; one shared budget across threads.
- Prompt caching is automatic: of 192.8k input tokens, 157.2k were cache reads, 35.6k cache writes and 50 uncached.
- Custom-tool and permission requests from subagent threads are cross-posted to the primary stream.
- `auto` permission policy is not a human checkpoint; human review requires `always_ask` or keeping the action outside the agent.

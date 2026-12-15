# Daily updates and learning log

PIP: Multi-tenant SaaS Billing Dispute Agent · Sounak Sarkar

Entries for 12 to 14 December were compiled on 15 December 2026 from the build log (`docs/BUILD_LOG.md`) and the git history. From 15 December, each entry is written on the day.

---

## Saturday 12 December 2026

**Update**
- Set up the project: git repository, secrets kept in a git-ignored `.env` and pushed to GCP Secret Manager by a script that checks every key first (test-mode Stripe keys only).
- Tested 16 Claude Managed Agents capabilities with live API calls on Haiku 5.5 (environments, versions, multi-agent threads, memory, vaults, budgets, outcomes, scheduling). The full test session cost USD 0.01.
- Wrote the Area 1 architecture, tenancy design and threat model.
- Built a synthetic billing dataset for 3 tenants: 20 test disputes with gold answers, 3 attack disputes, and an independent validator (1,534 checks; 11 of 11 planted errors caught).
- Built the 10-minute showcase deck.

**Learning log**
- Memory stores cannot be written from inside an agent's sandbox (HTTP 403). They have to be created by the backend, so tenant policy is mounted read-only in every dispute session.
- An archived deployment still reports `status: active`; `archived_at` is the real signal.
- Updating an agent with a stale version number is rejected (HTTP 409), which makes concurrent edits safe.
- The outcome grader caught an output that had the right numbers stored as text. A grader checks the contract, not just the values.
- Testing a validator with deliberately planted errors exposed a rule it was missing. A validator that passes everything has to be tested itself.

---

## Sunday 13 December 2026

**Update**
- Wrote the Area 1 approval document (17 pages, with a sign-off page).
- Area 2 built and running on the live system:
  - billing engine reproducing all 23 gold answers;
  - read-only billing MCP server, 44 tests, deployed to Cloud Run;
  - lead agent and three specialists;
  - a vault and a policy memory store per tenant;
  - an orchestrator with grading rubric and code validator.
- Final run: 19 of 20 test disputes correct on decision and amount; 3 of 3 attack disputes handled; root cause, approval routing and validator 23 of 23. The miss was fixed and re-checked.
- Baseline cost: 2.65 cents per dispute.

**Learning log**
- A specialist's tool calls and tokens live in its own thread's event stream, not the session's main stream. Per-agent cost has to be read thread by thread.
- A vault credential tied to the MCP server's URL gives each tenant its own identity without the token ever entering the agent's context.
- An upgrade produces two proration lines, an unused-time credit and a remaining-time charge. Billing errors have to be netted across them.
- Most grader failures were gaps in my rubric or instructions, not model errors. The rubric and the agent instructions must say exactly the same thing.
- With Haiku, exact field names and allowed values have to be spelled out. Terms like "claim", "false" versus "unverifiable" and "prompt injection" need precise definitions.
- The lead's checking loop uses about half of all tokens. That is the first target for the 40% cost reduction.
- After a small fix, re-check only the affected disputes (5 cents) rather than re-running all 20 (60 cents).

---

## Monday 14 December 2026

**Update**
- Decided the Stripe data path for Area 3 under a fixed budget (USD 5 more for model usage):
  - compared Stripe's official MCP server with our own MCP server reading Stripe;
  - chose our own server with a Stripe-backed data source, keeping tools, agents and cost per dispute unchanged.
- Stripe sandboxes cost nothing to use, and up to five can be created from my own account.

**Learning log**
- From 11 January 2027, Stripe's MCP server accepts only agent API keys or OAuth, not secret or restricted keys.
- Stripe's MCP server reads through one generic tool that returns raw Stripe objects, so it would cost far more tokens per dispute than compact, purpose-built tools.
- Stripe cannot backdate invoices, and one invoice cannot be paid twice. Historical dates go in metadata, and a duplicate payment is a separate charge linked to the invoice.
- Usage history, contracts and subscription change history belong in the tenant's own systems, not in Stripe.

---

## Tuesday 15 December 2026

**Update**
- Submitted the Area 1 architecture, tenancy design and threat model to the mentor for approval, one day after the 14 December date.
- Next, Area 3 (due 22 December):
  - read billing data from three Stripe sandboxes through our MCP server;
  - issue credits (credit note or refund) and send above-limit credits for approval;
  - detect repeated billing errors;
  - run the full 20-dispute evaluation on the final agents (target: at least 90% correct).
- Blocker: the three Stripe sandboxes and their keys.

**Learning log**
- (Written at end of day.)

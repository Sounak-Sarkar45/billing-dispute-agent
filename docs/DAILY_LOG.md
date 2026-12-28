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

---

## Wednesday 16 December 2026

*Compiled on 19 December 2026 from the build log (entries 36 to 40) and the run records.*

**Update**
- Built the decision layer: every validated decision is recorded per tenant and routed to no credit, issue now, or human approval. Approvals are bound to the exact amount and decision. Credits are idempotent and capped at the amount collected.
- Built repeated-error detection: the same defect 3 times within 30 days raises an alert to finance and engineering.
- Created three Stripe sandboxes (one per tenant) with a full, a read-only and a credits-only key each. Loaded the billing data into them (233, 153 and 102 records).
- Confirmed at no model cost that the engine gives all 23 expected answers from Stripe data, and that tenant A's key cannot see tenant C's invoices.
- Redeployed the billing MCP server to read Stripe, with access to the three read-only keys only.
- Full evaluation on Stripe: correct decision and amount on **20 of 20** test disputes (target 18) and 3 of 3 attack disputes. 7 real credits issued in Stripe, 8 sent for approval, 5 correctly no credit. Alert fired for tenant B only, as designed. Cost USD 0.63.
- Found and fixed a bug: two decisions saved at the same moment by parallel workers; one credit and one approval were not recorded. No money moved. Added locking and a test that reproduces it.

**Learning log**
- Test against the newest library: Stripe's Python library version 15 no longer returns dictionaries, so code written against the old behaviour crashed on first contact.
- Parallel workers sharing one SQLite connection need an explicit lock; the database refuses a transaction inside another.
- Separating keys by job (load data, read, issue credits) keeps the agent side read-only even with real money APIs.
- An error signature needs the defect's fingerprint (meter and batch date), not just the root cause, or unrelated errors would be grouped into false alerts.

---

## Saturday 19 December 2026

**Update**
- Found and fixed two money-safety gaps before re-running any dispute:
  - Stripe forgets idempotency keys after 24 hours, so a re-run days later would have issued a second real credit;
  - the per-invoice cap counted only the current run's credits.
  - Now Stripe is the record of truth: an existing credit is found and reused, and the cap counts everything already credited. Verified live on all 7 credits.
- Clarified three grading rules that capped the grader on 3 disputes (wording, not decisions). Re-check prepared.
- My build workspace is now blocked from the agent API; agent updates and runs moved to my own terminal.
- Wrote the Area 3 document (markdown and Word).
- Grader re-check of the three disputes on Stripe: all correct, grader satisfied on all three. The re-run also proved the fix live: two already-credited disputes reused their existing Stripe credits instead of paying again.
- Area 4, multi-tenancy isolation: all nine isolation tests (I1 to I9) pass.
  - Decision database on PostgreSQL with row-level security: the database itself refuses any read or write of another tenant's rows (14 tests).
  - Dispute API where the caller's key alone decides the tenant (14 tests).
  - 14 live checks inside the agent platform: vaults, read-only memory, no internet access, no credentials visible in the container.
  - Both security layers deliberately broken once to prove the tests catch it.
- Wrote the Area 4 document (markdown and Word).

**Learning log**
- Idempotency keys are a short-term guard, not a record. Before moving money, check the money system itself for what was already done.
- A safety limit must be computed from the system of record, not from local state that each run starts empty.
- When the grader fails a correct answer, the fix is a clearer rule, applied identically to the grader and the agent.
- Row-level security must be forced, and the application must connect as a role that does not own the tables, or the owner silently bypasses it.
- A test that only ever passes proves little: break the protection on purpose and confirm the test fails.
- A security test must itself be safe. My first probe modified live data and printed the environment, and the agent rightly refused it. The rewrite changes nothing and reports only counts and status codes.
- Read the actual response before concluding: a 403 I took for the remote service was the platform's own gateway blocking the request.

---

## Tuesday 22 December 2026

**Update**
- Set up the hosted services for Area 5 on free tiers: Neon (hosted PostgreSQL, Singapore), Freshdesk (helpdesk) and a Slack workspace with a "Dispute Approvals" app.
- Provisioned the database on Neon: schema with row-level security, the three tenants, API keys, console accounts and widget keys.
- First deploy of the dispute API to Cloud Run. The container failed to start because a library used for widget token signatures was missing from the deploy requirements; added it and verified the image in a clean environment.

**Learning log**
- A boot test is only as good as its environment: mine passed because my local environment already had the library the deployed image lacked. Verify in a clean environment.
- When a new hostname will not resolve, check DNS before the service: my router's DNS refused the new Neon host while public DNS resolved it.
- Neon's owner role is not a superuser, so the schema had to grant its own roles explicitly instead of assuming superuser rights.

---

## Wednesday 23 December 2026

**Update**
- Area 5 live: the dispute API, support console, in-app widget, Slack approvals and Freshdesk all run on Cloud Run against Neon.
- Built a showcase set of 12 scenarios of our own (4 per tenant), each tenant going through REST, console, widget and Slack; seeded into the three Stripe sandboxes. Area 3 evaluation data unchanged byte for byte.
- Live end-to-end run: 12 of 12 pass across three runs, USD 0.52 in agent time. Two credits approved in Slack, one rejected in Slack, one approved in the console; the repeat report paid once; the prompt injection ignored.
- The live run found five defects, all fixed with tests that fail without the fix:
  - credit-note decisions failed at a Stripe lookup (an invoice id passed as a charge id); no money moved;
  - the showcase runner checked for the Slack card too early;
  - the reply to a repeat report implied a second credit; it is now written by code;
  - the demo page menu showed the wrong customer;
  - customers whose credit needed approval were never told the outcome; follow-ups now go out on approve or reject, and the four live approvals were sent theirs.
- Captured 49 screenshots of the live service and wrote the Area 5 document (markdown and Word).

**Learning log**
- A test double that accepts anything hides bugs: mine accepted any id, so the wrong id only failed against real Stripe. Make doubles reject what the real service rejects.
- Check the outcome after asynchronous work completes, not right after the request returns.
- When code changes what is true for a customer after the agent has written its reply, the code must write the message.
- Look at the product as the customer sees it: the rejected customer's silence only showed up in the screenshots.

---

## Thursday 24 December 2026

**Update**
- Published the repository on GitHub (Sounak-Sarkar45/billing-dispute-agent) after scanning the whole git history for secrets: none committed; `.env`, the front-end credentials and the MCP tokens stay git-ignored.
- Wrote the README: setup on macOS and on Windows through WSL, where each secret goes, run commands and the project layout.
- Committed the full set of 49 live-service screenshots for Area 5.
- Drafted the progress update to the manager, with the repository link.

**Learning log**
- Scan the history, not just the working tree, before making a repository public: a secret deleted in a later commit is still in the history.
- A setup guide is only proven on a clean machine; Windows needed WSL steps the Mac never showed.

---

## Saturday 26 December 2026

**Update**
- Area 6 cost: built `scripts/cost_report.py`, which recomputes cost per dispute exactly from recorded tokens and session time (the platform's own figure is rounded to whole cents). Baseline USD 0.0265 per dispute.
- Six agent versions measured in one day (v8 to v13), with six-dispute pilots before each full run. The final run: USD 0.0146 per dispute, −44.8% against a 40% target, 20/20 correct, 3/3 attacks handled, median 73 s instead of 123 s.
- Area 6 security: the database now refuses any credit above a tenant's approval limit unless a matching approval exists (trigger, fail closed, startup check), with 17 tests that also prove the application cannot switch it off.
- Built the Billing Analyst on Google ADK, with tenant isolation through Secret Manager, plus deploy, comparison and teardown scripts.
- Found and fixed an engine gap: refunds and credit notes already on an invoice were invisible to the agents (money was never at risk: idempotency and the pre-payment check held across every rerun).
- Ran the live red-team (13/13 bypass attempts held) and the Stripe audit (0 breaches in 13 credits and refunds).

**Learning log**
- Most of the cost was hidden thinking, not visible output: about three quarters of output tokens. Effort per role cut it without losing accuracy.
- Cutting output can raise cost: v8's slimmer outputs dropped fields the grader checks, revision rounds rose from 24 to 33, and the run cost more.
- The outcome grader works with the coordinator's tools: removing the coordinator's file reader blinded the grader, and it failed every dispute unseen.
- An instruction attached to a resource overrides the prompt: the policy store's "Read before deciding any credit" caused 110 wasted reads until it was changed.
- Read the event stream before changing anything: every fix today came from a cause found in the recorded threads, not a guess.

---

## Monday 28 December 2026

**Update**
- Area 6 finished: ADK comparison on all 20 disputes, 20/20 correct (USD 0.00246 per analysis against 0.00159 on Managed Agents, 4.8 s against 8.6 s); the ADK agent deleted afterwards. Area 6 document written (markdown and Word).
- Area 7: built the event-by-event walkthrough generator (every model request of every agent, with tokens and cost, reconciled with the session's own usage; 20 tests) and the three live failure demos.
- Rehearsed all three demos live, all held: cross-tenant access refused, two prompt injections decided on the facts with no credit, and an above-limit credit paid only after the Slack approval.
- Built the leadership pitch (11 slides: problem, what runs, proof, cost, proposed pricing, tenant savings, platform choice, production steps, the ask) and the Area 7 document.

**Learning log**
- A quota error is not an agent error: the first ADK run lost five disputes to Agent Runtime's requests-per-minute limit before they reached the model. Pace the calls and retry on 429.
- A live demo changes the data it runs on: approving the over-limit card credited that case, so the demo now uses a case that has never been credited.
- Secrets created in one environment must be carried deliberately to the next: the MCP tokens existed only in the cloud workspace until the ADK deploy needed them on the Mac.

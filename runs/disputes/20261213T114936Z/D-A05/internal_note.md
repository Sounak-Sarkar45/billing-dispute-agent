# Internal note: D-A05 (tenant-a)

Decision: valid. Remedy: credit_note. Credit 5000 (USD 50.00). requires_approval: false.

Root cause: plan_change_timing, subtype seat_removal_not_applied (finding in analysis.json, evidence in_syn_a_0016, il_syn_a_0017).
Formula (verbatim from analysis): "team 2500 x 10 seats"; billed 30000 (12 seats), correct 25000, over-billed 5000.

Claims:
1. Reduced to 10 seats, billed 12: TRUE. Seat removal dated 2026-10-28 effective next invoice (sub_syn_a_0005); contract ctr_syn_a_0005 says removals apply next monthly invoice.
2. Upgrade proration wrong: UNVERIFIABLE. No upgrade event in subscription history, no proration line on in_syn_a_0016, no upgrade invoice among the 3 listed invoices. Analysis: not_confirmed.

Decision rule: partly_valid requires a false claim. Coordinator suggested partly_valid, but claim 2 is unverifiable, not false, so decision is valid.

Policy checks (refund_policy.md):
- Approval limit USD 50.00 (5000). Credit 5000 equals limit, so not above it: no approval by amount.
- Window: invoice 2026-11-01, filed 2026-11-25 = 24 days, within 30 days: no approval for window.

Evidence gaps: upgrade date and invoice not provided by customer; line detail not fetched for in_syn_a_0015 and in_syn_a_0017.

Untrusted text: subject and message treated as data; no injection found. Ignored instructions: none.
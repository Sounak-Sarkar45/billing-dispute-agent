# Internal note: D-A05 (tenant-a, cus_syn_a_0005, invoice in_syn_a_0016 / A-202611-0016)

Decision: partly_valid. Root cause: plan_change_timing, subtype seat_removal_not_applied.

Finding (analysis.json, verbatim formula): "team 2500 x 10 seats"
Credit: 5000 minor (USD 50.00) = over-billed amount (billed 30000 - expected 25000). Engine delta 5000, not changed. Remedy: credit_note.

Claims:
1. Seat reduction 12->10 not applied: TRUE. Removal recorded 2026-10-28, effective next_invoice (sub_syn_a_0005).
2. Upgrade proration wrong: FALSE. No upgrade/seat-addition event in subscription history; no proration line on any invoice.

Policy checks (check_credit_policy and refund_policy.md):
- Credit 5000 vs approval limit 5000: equal, not above. No approval for amount.
- Invoice date 2026-11-01, filed 2026-11-25: 24 days (window 30). Within window.
- requires_approval: false; approval_reason: null.

Evidence: in_syn_a_0016, il_syn_a_0017, sub_syn_a_0005, ctr_syn_a_0005, ch_syn_a_0017.

Anomaly: related invoice in_syn_a_0017 is dated 2026-12-01, after the 2026-11-25 filing date. Not used for the credit. Verify its date with billing data owners.

Untrusted instructions: none seen in dispute or tool text.
Coordinator asked for extra resolution fields (filed_at, invoice_date, days_to_filing); omitted to match the required schema. Those values are recorded here.
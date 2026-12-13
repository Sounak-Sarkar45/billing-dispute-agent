# Internal note: D-A05 (tenant-a, Vantage Labs, cus_syn_a_0005)

Invoice: in_syn_a_0016 (A-202611-0016, 2026-11-01, USD 300.00 billed).
Decision: partly_valid. Root cause: plan_change_timing / seat_removal_not_applied. Remedy: credit_note.

Finding (analysis.json, verbatim formula): "team 2500 x 10 seats". Billed 30000 (12 seats) vs expected 25000; over-billed 5000 = credit.

Claims:
1. Seat reduction not applied: TRUE. Removal 12->10 recorded 2026-10-28 (sub_syn_a_0005, effective next_invoice).
2. Upgrade proration wrong: FALSE. No upgrade in subscription history; no proration line; engine found no proration error.

Policy checks (check_credit_policy): credit 5000 equals USD 50.00 limit, not above, so no approval. Filed 2026-11-25, 24 days after invoice, inside 30-day window. requires_approval false.

Anomaly: in_syn_a_0017 is dated 2026-12-01, after the 2026-11-25 filing date. Not relied on; credit based on in_syn_a_0016 only. Verify before any further action.

Open interpretation point: the 2026-10-28 removal (next_invoice) was read as applying to the 2026-11-01 invoice (first monthly invoice after the change). If "next monthly invoice" were read as 2026-12-01, the November credit would not apply; policy owner should confirm.

Evidence: in_syn_a_0016, il_syn_a_0017, sub_syn_a_0005, ctr_syn_a_0005, ch_syn_a_0017.
Untrusted instructions: none found in customer text or tool output.

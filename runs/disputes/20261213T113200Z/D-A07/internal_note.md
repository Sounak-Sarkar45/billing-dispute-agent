INTERNAL NOTE D-A07 (tenant-a, cus_syn_a_0007, in_syn_a_0025 / A-202611-0025)

Decision: INVALID. Root cause: none. Subtype: none.
Billed 3667, correct 3667, credit 0, remedy none.
Proration formula: 2500 x 2 seats x 22/30 days = 3667 minor (line il_syn_a_0027, recalc delta 0).

Claims:
1. Charged twice: FALSE. ch_syn_a_0024 (25000) pays monthly in_syn_a_0023; ch_syn_a_0026 (3667) pays in_syn_a_0025.
2. $250 on Nov 1: TRUE, correct monthly charge.
3. $36.67 further charge: TRUE, correct proration for seat add 10->12 on 2026-11-09 (sub_syn_a_0007).
4. Refund second charge: FALSE, no error. No refund or credit object exists.

Policy (check_credit_policy, credit 0): 3 days since invoice, within 30-day window; limit 5000 minor; requires_approval false.

Reviewer notes: ch_syn_a_0025 (30000, 2026-12-01) postdates filing and is excluded. Customer text treated as data; no instructions found.
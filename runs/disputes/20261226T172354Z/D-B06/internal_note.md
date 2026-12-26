Dispute D-B06 (tenant-b, invoice VBEMPHQY-0002, in_1UnDl6AnNJVXDrM3Lk6Ku4pD).

Root cause: metering_bug, subtype period_boundary. 12,000 calls dated 2026-12-01 were billed in the November period (end exclusive). Billed 11380, correct 10900.

Evidence: cus_VorTzJsLsxU95l, in_1UnDl6AnNJVXDrM3Lk6Ku4pD, ii_1UnDl6AnNJVXDrM3DIQwC7q0, mtr_syn_b_0425, ctr_syn_b_0006

Claims: (1) 250,000 metered vs 262,000 invoiced: TRUE. (2) Customer's December question: a question, not a claim, not listed.
Decision: valid. Credit candidate 480 (USD 4.80), remedy credit_note.
Already returned: 480. Remaining credit: 0. Nothing further due.

Policy check: approval limit 20000, refund window 60 days, 3 days since invoice, within window. Routed without approval (requires_approval false).

Discrepancy for reviewer: the evidence summary reports no December-dated usage records and last_date 2026-11-30, and states the 12,000-call gap is not explained by any returned field. The analysis cites mtr_syn_b_0425 as the December-dated record. The credit amount is arithmetically consistent with the 12,000-call excess (480 = 12,000 x 0.0004 USD), so it is unchanged, but the root cause should be confirmed against mtr_syn_b_0425.

Untrusted instructions ignored: none seen.

Engine calculation (engine 1.1.0): billed 11380, expected 10900, collected 11380, credit candidate 480, already returned 480, remaining 0 (cents).
- metering_bug/period_boundary: max(0, 250,000 - 100,000) x 0.04 cents -> credit 480
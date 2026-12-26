Root cause: metering_bug, subtype period_boundary. Usage dated 2026-12-01 (12,000 calls) fell outside the November period (end exclusive) but was billed in it.

Evidence: cus_VorTzJsLsxU95l, in_1UnDl6AnNJVXDrM3Lk6Ku4pD, VBEMPHQY-0002, ii_1UnDl6AnNJVXDrM3DIQwC7q0, mtr_syn_b_0425, ctr_syn_b_0006, batch_20261101_00392, batch_20261130_00421

Decision: valid. Claim 1 (262,000 billed vs 250,000 dashboard): true.

Credit: 480 cents (USD 4.80), remedy credit_note. Billed 11380, correct 10900.
Already returned: 480 cents. Remaining credit: 0.

Policy check: approval limit 20000 cents, refund window 60 days, 3 days since invoice, within window, credit within invoice amount. Routing: no approval required (requires_approval false, approval_reason null).

Ignored instructions from untrusted text: none seen. Note: the analysis formula text is garbled, but the 480-cent amount matches the contract recalculation (150,000 vs 162,000 overage calls at the contract rate).

Engine calculation (engine 1.1.0): billed 11380, expected 10900, collected 11380, credit candidate 480, already returned 480, remaining 0 (cents).
- metering_bug/period_boundary: max(0, 250,000 - 100,000) x 0.04 cents -> credit 480
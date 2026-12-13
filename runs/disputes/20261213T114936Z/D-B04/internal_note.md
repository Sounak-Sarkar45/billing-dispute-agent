Internal note - D-B04 (tenant-b, cus_syn_b_0004, in_syn_b_0008)

Decision: invalid. Credit 0, remedy none.
Root cause: none (subtype null).

Claim verdicts:
1. "November overage is way above normal": unverifiable. Billed overage matches contract; no baseline beyond prior invoice in_syn_b_0007 (6500).
2. "Metering is broken": false. No duplicate batches; 30 records sum to 310000 = calls_billed.

Finding (analysis.json calculation_steps, verbatim):
"Line il_syn_b_0016 API calls Nov 2026 (310,000 calls, 100,000 included): billed 8400, expected 8400, tax 0/0, delta 0; calls_raw=calls_unique=calls_billed=310000"
Contract: overage = max(0, calls - included) x USD 0.0004 = 8400 minor; total 4900 + 8400 = 13300.

Evidence: in_syn_b_0008, il_syn_b_0015, il_syn_b_0016, ch_syn_b_0008, sub_syn_b_0004, ctr_syn_b_0004, in_syn_b_0007, mtr_syn_b_0270/0271.

Policy (refund_policy.md): Credits section (no credit unless over-billed; none here, billed = expected 13300). Approval section (USD 200.00 limit, 60-day window); check_credit_policy(0): 5 days, within window, requires_approval false.

Approval routing: none required, because the credit is 0 (no over-billing), filed 5 days after the invoice (within the 60-day window), and 0 is below the USD 200.00 limit.

Data gaps:
- get_subscription returned no change history or effective dates; only current items and start_date 2026-07-01.
- Contract tax_exemption is the string "none"; customer tax_exempt false; tax 0/0.

Untrusted text: no instructions or injection found.
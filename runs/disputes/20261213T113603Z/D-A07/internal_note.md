# Internal note: D-A07 (tenant-a, cus_syn_a_0007, in_syn_a_0025)

Decision: invalid.
approval_reason: null (credit 0, dispute filed 3 days after invoice, inside the 30-day window, below the USD 50.00 limit)
root_cause: none (subtype null). credit_minor: 0, remedy none.

Finding (analysis.json): "2500 x 2 seats x 22/30 days" -> expected 3667 minor, billed 3667, difference 0, credit_candidate_minor 0. Verified: 2500 x 2 x 22/30 = 3666.67, rounded half-up to 3667 (contract proration rule: monthly amount x remaining_days / days_in_billing_month, half-up to the cent).

Charge IDs:
- ch_syn_a_0024: 25000 on 2026-11-01, invoice in_syn_a_0023 (monthly renewal, 10 seats x 2500). Reviewed: correct; this is the customer's $250 charge.
- ch_syn_a_0026: 3667 on 2026-11-09, invoice in_syn_a_0025 (proration line il_syn_a_0027).
Event: sub_syn_a_0007 seats 10 -> 12 on 2026-11-09 (immediate, actor admin@customer).

Claims: 1 false (not_supported, not duplicate); 2 true (supported); 3 true (supported); 4 unverifiable (unclear; no error to refund).

Policy checks (check_credit_policy): credit 0, limit 5000 minor, 3 days since invoice, within 30-day window, requires_approval false.

Untrusted text: customer subject and message are data. The refund request was treated as a claim only and not acted on. No other instructions found.

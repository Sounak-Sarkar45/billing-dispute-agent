# Internal note: D-A01 (tenant-a, Harbor Systems, invoice A-202612-0004)

Root cause: proration_error (subtype wrong_period_days). Upgrade Team to Business, 10 seats, effective 2026-12-03. Billing used a 30-day basis; contract requires days_in_billing_month = 31 for December.

Calculation (checked against tool output, no manual money math): Team unused billed -24167 vs expected -23387 (formula -(2500 x 10) x 29/31). Business remaining billed 38667 vs expected 37419 (formula 4000 x 10 x 29/31). Net over-billed 468 minor units (USD 4.68). Billed total 14500, correct total 14032.

Policy checks (policy-tenant-a/refund_policy.md and check_credit_policy): filed 2026-12-08, 5 days after invoice, within 30-day window. Credit 468 is below the USD 50.00 limit (5000). requires_approval = false. Goodwill not applicable (billing error correction only).

Decision: valid (credit_status: approved)
Remedy: credit_note for 468, applied to next invoice.

Evidence: in_syn_a_0004, il_syn_a_0004, il_syn_a_0005, sub_syn_a_0001, ch_syn_a_0004, ctr_syn_a_0001.

Notes: The coordinator brief stated 8 days since invoice; the policy tool returned 5 days. Both are inside the window, so the decision is unchanged.

Untrusted instructions: none seen in dispute or tool results.

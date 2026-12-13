# Internal note: D-A01 (tenant-a, cus_syn_a_0001, in_syn_a_0004)

Decision: valid. Root cause: proration_error, subtype wrong_period_days.

Formula (contract ctr_syn_a_0001: monthly x remaining_days / days_in_billing_month, half-up):
- Unused Team: 2500 x 10 x 29/31 = 23387
- Remaining Business: 4000 x 10 x 29/31 = 37419
- Correct net: 14032. Billed: 14500 (lines used 30-day denominator: 24167 and 38667).
- Credit: 14500 - 14032 = 468.

Claims: all four true (upgrade 2026-12-03, 10 seats, charge higher than correct, charge check requested; no duplicate invoice or payment).

Evidence: in_syn_a_0004, il_syn_a_0004, il_syn_a_0005, ch_syn_a_0004, sub_syn_a_0001, ctr_syn_a_0001.

Credit: 468 minor (USD 4.68), type credit_note.

Approval: not required. 468 is under the 5000 limit; dispute filed 2026-12-08, 5 days after invoice, within the 30-day window (check_credit_policy: requires_approval false).

Next steps: issue credit note for 468 against in_syn_a_0004; send customer_reply.md.

Untrusted instructions: none found in customer text or tool fields.

Customer name was not in the inputs, so the greeting is generic ("Hello,").
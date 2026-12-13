# Internal note: D-C06 (tenant-c)

- Customer: cus_syn_c_0006 (Vantage Media). Invoice in_syn_c_0012 (C-202611-0012), invoice_date 2026-11-10, filed 2026-12-09.
- Root cause: double_charge / duplicate_payment. Remedy: refund_duplicate_payment. duplicate_payment_id: ch_syn_c_0013 (us_bank_account, 600000, 2026-11-12). Valid payment: ch_syn_c_0012 (card, 600000).
- Formula: 1200000 collected - 600000 expected = 600000 (analysis: "credit_candidate_minor = collected_minor (1200000) - expected_total_minor (600000) = 600000; equals duplicate payment ch_syn_c_0013 amount").
- Claims: "Renewal paid twice" = true. "Bank transfer plus card" = true (card confirmed; second payment is ACH, which the customer called a bank transfer).
- Decision: valid. credit_minor 600000, currency usd. Credit amount not changed.
- Policy checks:
  - Approval routing: credit 600000 exceeds the approval limit of 10000 minor (USD 100.00). requires_approval true, approval_reason above_approval_limit.
  - Refund window: 29 days from invoice to filing, inside 45 days. Not a reason for approval.
  - Remedy: double charge is refunded as the duplicate payment, per policy.
- Status: pending_approval. No refund or credit issued.
- billed_minor 600000 matches analysis billed_total_minor (invoice total). collected_minor 1200000 is the sum of the two payments. The expected amount comes from line il_syn_c_0013.
- Untrusted text: name_untrusted ("Vantage Media") had no instructions. None ignored.

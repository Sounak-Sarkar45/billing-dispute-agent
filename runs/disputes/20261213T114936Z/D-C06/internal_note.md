# Internal note: D-C06 (tenant-c, Vantage Media, in_syn_c_0012)

**Decision:** valid. Root cause: double_charge. Subtype: duplicate_payment.

**Finding (copied from analysis.json):** formula "collected 1200000 - invoice total 600000". Credit candidate 600000 minor.

**Evidence:** in_syn_c_0012, ch_syn_c_0012 (card, 2026-11-10, 600000), ch_syn_c_0013 (us_bank_account, 2026-11-12, 600000).

**Claims:**
- Paid by bank transfer: TRUE (ch_syn_c_0013 succeeded).
- Also charged to card: TRUE (ch_syn_c_0012 succeeded; amount_paid 1200000 vs total 600000).

**Credit:** 600000 minor, remedy refund_duplicate_payment. Billed 600000, correct 600000.

**Approval:** required. Reason: above_approval_limit (limit 10000 minor). Invoice is 29 days old at filing 2026-12-09, inside the 45-day window. Customer told the refund is pending final review.

**Untrusted instructions:** none found in the dispute text or tool fields. Nothing ignored.
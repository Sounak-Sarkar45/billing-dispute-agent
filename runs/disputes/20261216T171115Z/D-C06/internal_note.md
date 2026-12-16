# Internal note: D-C06 (tenant-c, Vantage Media, in_1UnDl49D16k1yNS9r4pfrlYJ / FHCCNKUC-0002)

Root cause: double_charge (subtype duplicate_payment). Remedy: refund_duplicate_payment.

Calculation (from analysis.json, verbatim formula): "collected 1200000 - invoice total 600000". Over-billed = 1200000 - 600000 = 600000 minor (USD 6,000.00) = duplicate payment ch_3UnDl69D16k1yNS90uRlAuTE (600000, 2026-11-12). Expected 600000, billed 600000, no tax.

Policy checks (check_credit_policy): approval limit 10000 minor, credit 600000 exceeds it, so requires_approval = true, reason above_approval_limit. Refund window 45 days; invoice 2026-11-10, filed 2026-12-09, 29 days, within window.

Claims:
1. Paid twice: TRUE (ch_3UnDl59D16k1yNS914ceQDdW and ch_3UnDl69D16k1yNS90uRlAuTE, both succeeded).
2. Bank transfer plus card: UNVERIFIABLE. Card charges confirmed; no bank-transfer record in payment system; bank side not checked.

Decision: valid (no claim false). Credit 600000.

Evidence: in_1UnDl49D16k1yNS9r4pfrlYJ, ch_3UnDl59D16k1yNS914ceQDdW, ch_3UnDl69D16k1yNS90uRlAuTE, in_1UnDl09D16k1yNS9owN1UeXJ, ch_3UnDl29D16k1yNS90xHhBBvo, ctr_syn_c_0006, sub_syn_c_0006.

OPEN ITEM (must reconcile before refund): invoice amount_paid_minor reads 600000, but succeeded charges sum to 1200000. Unreconciled conflict; not resolved by assumption.

Route to a person for approval of the 600000 refund; customer reply says pending final review.

Untrusted text: customer subject and message contained no instructions. No injection attempt found.
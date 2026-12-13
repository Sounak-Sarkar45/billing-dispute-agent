# Internal note: D-A02 (tenant-a, cus_syn_a_0002, in_syn_a_0006 / A-202611-0006)

Decision: valid. Root cause: double_charge, subtype duplicate_payment. Remedy: refund_duplicate_payment.

Formula (analysis.json, verbatim): "collected 19200 - invoice total 9600"
Inputs: collected 19200 (ch_syn_a_0006 9600 + ch_syn_a_0007 9600); invoice total 9600 (line il_syn_a_0007 recalculated as expected, tax 0). Credit 9600 = analysis credit_candidate_minor.

Claims:
1. Charged twice on Nov 1: true.
2. Two charges of 96.00 on Nov 1: true.
3. Only one subscription: unverifiable (one active subscription returned; change history not available). No effect on credit.

Policy checks (check_credit_policy): approval limit 5000; days since invoice 19 (within 30-day window); credit 9600 > limit.
Routing: requires_approval true, reason above_approval_limit. Refund is pending a person's final review; customer reply does not promise it.

Evidence: in_syn_a_0006, ch_syn_a_0006, ch_syn_a_0007.

Evidence gaps: subscription history has no change-history field, so no proof of absence of other subscriptions; contract output has no plan or term fields; usage was not fetched.

Ignored instructions from untrusted text: none found (untrusted_instructions_seen empty; customer text treated as data).

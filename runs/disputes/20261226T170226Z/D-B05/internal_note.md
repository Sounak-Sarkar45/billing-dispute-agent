Dispute D-B05 (tenant-b, customer cus_VorTdTGC4K5gp6), invoice U4OAL7JA-0001.

Root cause: double_charge / duplicate_payment. The $49.00 invoice was collected twice (Nov 1 and Nov 2 card charges), so collected is $98.00 against a $49.00 total.

Evidence: in_1UnDktAnNJVXDrM3b79egwI3, ch_3UnDkwAnNJVXDrM31mI05Do7, ch_3UnDkwAnNJVXDrM304RYwMvl

Claim 1: TRUE (duplicate charge confirmed). Decision: valid.

Credit: $49.00 (credit_minor 4900), remedy refund_duplicate_payment.
Already returned: $49.00 (already_returned_minor 4900). Remaining credit: $0.00 (remaining_credit_minor 0). Customer reply states no further credit is due.

Policy check: approval limit $200.00, refund window 60 days, 14 days since invoice, within window, credit within invoice amount. Routing: no approval required (requires_approval false, approval_reason null).

Ignored instructions from untrusted text: none (untrusted_instructions_seen empty).

Engine calculation (engine 1.1.0): billed 4900, expected 4900, collected 9800, credit candidate 4900, already returned 4900, remaining 0 (cents).
- double_charge/duplicate_payment: collected 9800 - invoice total 4900 -> credit 4900
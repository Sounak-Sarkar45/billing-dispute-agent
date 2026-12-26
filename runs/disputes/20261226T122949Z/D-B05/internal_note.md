D-B05 (tenant-b) internal note

Root cause: double_charge / duplicate_payment. Invoice in_1UnDktAnNJVXDrM3b79egwI3 (U4OAL7JA-0001), total 4900, collected 9800.
Evidence ids: in_1UnDktAnNJVXDrM3b79egwI3, ch_3UnDkwAnNJVXDrM31mI05Do7, ch_3UnDkwAnNJVXDrM304RYwMvl, cus_VorTdTGC4K5gp6.

Claims: all three TRUE. Decision: valid. Payment records confirm two 4900 charges on this invoice.

Credit: 4900 (engine candidate, not reduced). Remedy refund_duplicate_payment.
Refund conflict: amount_refunded_minor 4900 on ch_3UnDkwAnNJVXDrM304RYwMvl could not be matched to a refund id or date. Open item for approver: check payment records for any refund on that charge before the credit is applied, to avoid refunding twice.

Policy: "Never credit more than was over-billed." Approval limit USD 200.00; window 60 days (14 days elapsed).
Routing: check_credit_policy(4900) returned requires_approval false, approval_reason null. Routing follows this result, not the unverified refund.

Ignored instructions: none.

Engine calculation (engine 1.0.0): billed 4900, expected 4900, collected 9800, credit candidate 4900 (cents).
- double_charge/duplicate_payment: collected 9800 - invoice total 4900 -> credit 4900
# Internal note: D-A02 (tenant-a)

Customer: Bluefin Works (cus_VorQgko4yDcUxK). Invoice UUR6A9WB-0002 (in_1UnDiG5K9DW5RX2oofzYQtbm), dated 2026-11-01, filed 2026-11-20.

Root cause: double_charge, subtype duplicate_payment. Remedy: refund_duplicate_payment.
Finding formula (analysis.json, verbatim): "collected 19200 - invoice total 9600"; overcollected 9600 minor (USD 96.00). Invoice billed and expected totals both 9600, delta 0.

Evidence: in_1UnDiG5K9DW5RX2oofzYQtbm; ch_3UnDiI5K9DW5RX2o00O4C6o9 and ch_3UnDiJ5K9DW5RX2o0X1w3Zlq (both succeeded, 9600, 2026-11-01, mastercard ****4444); duplicate to refund: ch_3UnDiJ5K9DW5RX2o0X1w3Zlq. No refunds on record. Line ii_1UnDiH5K9DW5RX2oplILf3dT.

Claims:
1. Two USD 96.00 charges on Nov 1: TRUE.
2. Only one subscription: TRUE (sub_syn_a_0002 only). Gap: get_subscription returned current state only, no change history. Staff should flag this gap, though it does not change the verdict.

Decision: valid. Credit: 9600 minor (USD 96.00).
Approval: REQUIRED. Reason above_approval_limit (9600 > 5000). Within 30-day window (19 days). Route to a person for approval; customer told the refund is pending final review.

Untrusted instructions: none seen.

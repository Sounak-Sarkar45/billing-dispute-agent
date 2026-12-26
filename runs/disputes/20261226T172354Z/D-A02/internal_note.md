# Internal note: D-A02 (tenant-a)

Root cause: double_charge, subtype duplicate_payment. Invoice UUR6A9WB-0002 (in_1UnDiG5K9DW5RX2oofzYQtbm) total 9600 was collected twice (19200) by the same mastercard ending 4444 on 2026-11-01.

Evidence: cus_VorQgko4yDcUxK, in_1UnDiG5K9DW5RX2oofzYQtbm, ii_1UnDiH5K9DW5RX2oplILf3dT, ch_3UnDiJ5K9DW5RX2o0X1w3Zlq, ch_3UnDiI5K9DW5RX2o00O4C6o9, sub_syn_a_0002, in_1UnDiD5K9DW5RX2oP8xcc0rK, in_1UnDiL5K9DW5RX2oFikwGv5x, ctr_syn_a_0002

Claims:
- Two $96.00 charges on Nov 1: TRUE (two succeeded payments, ch_3UnDiJ5K9DW5RX2o0X1w3Zlq and ch_3UnDiI5K9DW5RX2o00O4C6o9).
- Only one subscription: TRUE (sub_syn_a_0002 only).

Decision: valid. Remedy: refund_duplicate_payment.
Credit: 9600 cents (USD 96.00), the whole overcharge.
Already returned: 0. Remaining credit: 9600 cents.

Policy check: approval limit 5000 cents; refund window 30 days; invoice is 19 days old (within window). Routed to human approval: above_approval_limit.

Untrusted instructions ignored: none seen.

Engine calculation (engine 1.1.0): billed 9600, expected 9600, collected 19200, credit candidate 9600, already returned 0, remaining 9600 (cents).
- double_charge/duplicate_payment: collected 19200 - invoice total 9600 -> credit 9600
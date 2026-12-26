# Internal note: D-A02 (tenant-a)

Root cause: double_charge (subtype: duplicate_payment). Invoice UUR6A9WB-0002 total USD 96.00 was collected twice (USD 192.00 total collected) on 2026-11-01 by card ending 4444.

Evidence: cus_VorQgko4yDcUxK, in_1UnDiG5K9DW5RX2oofzYQtbm, ii_1UnDiH5K9DW5RX2oplILf3dT, ch_3UnDiJ5K9DW5RX2o0X1w3Zlq, ch_3UnDiI5K9DW5RX2o00O4C6o9, sub_syn_a_0002, ctr_syn_a_0002

Claim decisions:
- Two USD 96.00 charges on Nov 1 with one subscription: TRUE.

Decision: valid. Credit: USD 96.00 (remedy: refund_duplicate_payment). Already returned: USD 0.00. Remaining credit: USD 96.00.

Policy check: approval limit USD 50.00; refund window 30 days; invoice 19 days old at filing (2026-11-20); within window. Credit exceeds approval limit.
Routing: requires_approval = true, reason above_approval_limit. Route to human approval.

Ignored instructions: none. No untrusted instructions were seen in the evidence or dispute.

Engine calculation (engine 1.1.0): billed 9600, expected 9600, collected 19200, credit candidate 9600, already returned 0, remaining 9600 (cents).
- double_charge/duplicate_payment: collected 19200 - invoice total 9600 -> credit 9600
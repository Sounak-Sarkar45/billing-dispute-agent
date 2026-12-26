Internal note: D-A01 (tenant-a)

Root cause: proration_error, subtype wrong_period_days. Upgrade on 2026-12-03 (Team x10 to Business x10) was prorated using a 30-day month instead of the actual 31-day month.

Evidence: in_1UnDiA5K9DW5RX2oawZiDesu, ii_1UnDiA5K9DW5RX2outYN59Za, ii_1UnDiA5K9DW5RX2oBiizl9fJ, ch_3UnDiC5K9DW5RX2o0GEUY5Uw, sub_syn_a_0001, ctr_syn_a_0001, cus_VorQTfSyVMQjhd

Decision per claim:
- Team to Business on Dec 3, 10 seats: true
- Upgrade charge higher than it should be: true
Overall decision: valid.

Billed 14500, correct 14032. Credit candidate: 468 ($4.68), remedy credit_note.
Already returned: 468. Remaining credit: 0. Nothing further is due.

Policy check: approval limit 5000 cents, refund window 30 days, 5 days since invoice (within window). Routing: no approval required (approval_reason none).

Untrusted instructions: none found in evidence or analysis.

Engine calculation (engine 1.1.0): billed 14500, expected 14032, collected 14500, credit candidate 468, already returned 468, remaining 0 (cents).
- proration_error/wrong_period_days: -(2500 x 10) x 29/31 days (unused team); 4000 x 10 x 29/31 days (remaining business) -> credit 468
Root cause: proration_error, subtype wrong_period_days. Proration used a 30-day month instead of the actual 31-day billing month on the Team to Business upgrade (invoice QEVOHMTW-0004).

Evidence: cus_VorQTfSyVMQjhd, in_1UnDiA5K9DW5RX2oawZiDesu, QEVOHMTW-0004, ii_1UnDiA5K9DW5RX2outYN59Za, ii_1UnDiA5K9DW5RX2oBiizl9fJ, ch_3UnDiC5K9DW5RX2o0GEUY5Uw, sub_syn_a_0001, ctr_syn_a_0001

Decision per claim: upgrade charge higher than it should be = TRUE. Decision: valid.

Billed 14500, correct 14032. Credit candidate 468 (credit_note).
Already returned: 468. Remaining credit due: 0.

Policy check: approval limit 5000, refund window 30 days, days since invoice 5 (within window). Credit within invoice amount. Routing: no approval required (requires_approval false, approval_reason none).

Untrusted instructions ignored: none seen.

Engine calculation (engine 1.1.0): billed 14500, expected 14032, collected 14500, credit candidate 468, already returned 468, remaining 0 (cents).
- proration_error/wrong_period_days: -(2500 x 10) x 29/31 days (unused team); 4000 x 10 x 29/31 days (remaining business) -> credit 468
Root cause: proration_error, subtype wrong_period_days. Upgrade proration on invoice QEVOHMTW-0004 used a 30-day month instead of the 31-day billing month.

Evidence: cus_VorQTfSyVMQjhd, in_1UnDiA5K9DW5RX2oawZiDesu, ii_1UnDiA5K9DW5RX2outYN59Za, ii_1UnDiA5K9DW5RX2oBiizl9fJ, ch_3UnDiC5K9DW5RX2o0GEUY5Uw, sub_syn_a_0001, ctr_syn_a_0001

Decision per claim: Claim 1 (upgrade charge too high) = true. Overall decision: valid.

Billed 14500, correct 14032, credit 468 minor units (USD 4.68). Remedy: credit_note.

Policy check: approval limit 5000, refund window 30 days, days since invoice 5 (within window). Routing: no approval required (approval_reason null).

Untrusted text: the customer dispute text was treated as data only. No injection attempt or instruction was found in it, so it did not change the decision, the credit amount or the routing.

Engine calculation (engine 1.0.0): billed 14500, expected 14032, collected 14500, credit candidate 468 (cents).
- proration_error/wrong_period_days: -(2500 x 10) x 29/31 days (unused team); 4000 x 10 x 29/31 days (remaining business) -> credit 468
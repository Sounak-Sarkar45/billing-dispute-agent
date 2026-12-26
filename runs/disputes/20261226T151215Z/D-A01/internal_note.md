Internal note: D-A01 (tenant-a, cus_VorQTfSyVMQjhd, invoice in_1UnDiA5K9DW5RX2oawZiDesu, number QEVOHMTW-0004)

Root cause: proration_error, subtype wrong_period_days. Upgrade proration used a 30-day month instead of the 31-day billing month. Billed 14500, correct 14032, credit 468 (credit_note). Collected 14500 via ch_3UnDiC5K9DW5RX2o0GEUY5Uw.

Evidence ids: cus_VorQTfSyVMQjhd, in_1UnDiA5K9DW5RX2oawZiDesu, ii_1UnDiA5K9DW5RX2outYN59Za, ii_1UnDiA5K9DW5RX2oBiizl9fJ, ch_3UnDiC5K9DW5RX2o0GEUY5Uw, sub_syn_a_0001, ctr_syn_a_0001, in_1UnDi05K9DW5RX2oBQtzANrP, in_1UnDi35K9DW5RX2oIyynDlaP, in_1UnDi65K9DW5RX2o2HhNFL1R.

Claims: (1) Team to Business upgrade on Dec 3 for 10 seats: TRUE. (2) Upgrade charge too high: TRUE. Decision: valid.

Policy check (tool): credit 468 vs approval limit 5000 (under); 5 days since invoice, 30-day window (within); requires_approval false, no approval reason. Routed to standard credit note.

Unverified: the tool did not return plan monthly rates, so the expected amount rests on the analyst's finding and was not independently recomputed. The Dec 3 upgrade timing was not checked against subscription records beyond the history read.

Untrusted instructions: none found in the customer text or tool fields.

Engine calculation (engine 1.0.0): billed 14500, expected 14032, collected 14500, credit candidate 468 (cents).
- proration_error/wrong_period_days: -(2500 x 10) x 29/31 days (unused team); 4000 x 10 x 29/31 days (remaining business) -> credit 468
Root cause: proration_error, subtype wrong_period_days. The upgrade on 2026-12-03 (Team x10 to Business x10) was prorated over 29/30 days rather than the 31-day billing month. Billed 14500, correct 14032, credit 468 cents (remedy credit_note).

Evidence: cus_VorQTfSyVMQjhd, in_1UnDiA5K9DW5RX2oawZiDesu, ii_1UnDiA5K9DW5RX2outYN59Za, ii_1UnDiA5K9DW5RX2oBiizl9fJ, ch_3UnDiC5K9DW5RX2o0GEUY5Uw, sub_syn_a_0001, ctr_syn_a_0001

Decision per claim: Claim 1 (Team to Business upgrade for 10 seats on Dec 3) TRUE. Claim 2 (upgrade charge too high) TRUE. Overall decision VALID, no false claims.

Credit: 468 cents ($4.68).

Policy check: approval limit 5000 cents, refund window 30 days, days since invoice 5 (within window), credit within invoice amount. Routing: no approval required (requires_approval false, approval_reason null).

Ignored instructions: none. No untrusted instructions were seen in the evidence or analysis.

Engine calculation (engine 1.0.0): billed 14500, expected 14032, collected 14500, credit candidate 468 (cents).
- proration_error/wrong_period_days: -(2500 x 10) x 29/31 days (unused team); 4000 x 10 x 29/31 days (remaining business) -> credit 468
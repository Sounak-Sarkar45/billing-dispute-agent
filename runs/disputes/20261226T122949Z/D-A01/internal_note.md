# Internal note: D-A01 (tenant-a)

Root cause: proration_error, wrong_period_days. Upgrade on 2026-12-03 prorated over 30 days; contract requires December's 31. Billed 14500, correct 14032, credit 468 (credit_note).

Claims: (1) Team to Business on Dec 3, 10 seats: true. (2) Charge too high: true. Ask to check is a request.

Evidence: in_1UnDiA5K9DW5RX2oawZiDesu, ii_1UnDiA5K9DW5RX2outYN59Za, ii_1UnDiA5K9DW5RX2oBiizl9fJ, ch_3UnDiC5K9DW5RX2o0GEUY5Uw, sub_syn_a_0001, ctr_syn_a_0001, cus_VorQTfSyVMQjhd.

Routing: 468 is under the approval limit, and the dispute was filed inside the refund window. No approval required.

Open check: Business price (4000/seat) is inferred, not from a pricing tool. No injection observed. Nothing applied.

Engine calculation (engine 1.0.0): billed 14500, expected 14032, collected 14500, credit candidate 468 (cents).
- proration_error/wrong_period_days: -(2500 x 10) x 29/31 days (unused team); 4000 x 10 x 29/31 days (remaining business) -> credit 468
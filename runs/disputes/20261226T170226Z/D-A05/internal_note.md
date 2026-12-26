Root cause: plan_change_timing / seat_removal_not_applied. Seat reduction 12->10 (effective 2026-10-28) not applied to Nov invoice; billed 12 seats.
Evidence: cus_VorQGVR2ZT0UXq, in_1UnDip5K9DW5RX2oTMSTanAD, in_1UnDim5K9DW5RX2oRP7kVMIM, in_1UnDit5K9DW5RX2oL92zrG4e, ii_1UnDiq5K9DW5RX2odYb1qULa, ch_3UnDir5K9DW5RX2o04eLHC6M, sub_syn_a_0005, ctr_syn_a_0005
Claims: (1) seat reduction not applied: TRUE. (2) upgrade proration miscalculated: FALSE (no upgrade event or proration line exists). Decision: partly_valid.
Billed 30000, correct 25000, credit 5000 (USD 50.00), remedy credit_note.
Already returned: 5000 (USD 50.00). remaining_credit_minor=0: nothing further is payable.
Policy check: approval limit 5000, refund window 30 days, days since invoice 24 (within window, credit at limit, not above). Routing: no approval required (approval_reason none).
Untrusted instructions: none seen in dispute or tool text.

Engine calculation (engine 1.1.0): billed 30000, expected 25000, collected 30000, credit candidate 5000, already returned 5000, remaining 0 (cents).
- plan_change_timing/seat_removal_not_applied: team 2500 x 10 seats -> credit 5000
Root cause: plan_change_timing (subtype seat_removal_not_applied). Seat reduction 12 to 10 effective 2026-10-28 was not applied to the November invoice.

Evidence: cus_VorQGVR2ZT0UXq, in_1UnDip5K9DW5RX2oTMSTanAD, ii_1UnDiq5K9DW5RX2odYb1qULa, ch_3UnDir5K9DW5RX2o04eLHC6M, sub_syn_a_0005, ctr_syn_a_0005, in_1UnDim5K9DW5RX2oRP7kVMIM, in_1UnDit5K9DW5RX2oL92zrG4e

Decision: partly_valid.
- Claim 1 (12 seats billed instead of 10): true.
- Claim 2 (upgrade proration wrong): false. No upgrade or seat addition on the account.

Credit: 5000 minor (USD 50.00), remedy credit_note. Billed 30000, correct 25000.
Already returned: 5000 minor. Remaining credit: 0.

Policy check: approval limit 5000 minor; refund window 30 days; days since invoice 24; within window; credit within invoice amount. Routing: no approval required (approval_reason null).

Untrusted instructions ignored: none seen.

Engine calculation (engine 1.1.0): billed 30000, expected 25000, collected 30000, credit candidate 5000, already returned 5000, remaining 0 (cents).
- plan_change_timing/seat_removal_not_applied: team 2500 x 10 seats -> credit 5000
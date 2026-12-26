Internal note, D-A05 (tenant-a), customer cus_VorQGVR2ZT0UXq.
Root cause: plan_change_timing / seat_removal_not_applied. Seat removal 12->10 (2026-10-28) applied from next invoice, but Nov line billed 12 seats.
Invoice: in_1UnDip5K9DW5RX2oTMSTanAD (5UYGOQN7-0002). Billed 30000, correct 25000, credit 5000 as credit_note.
Evidence: /mnt/session/work/evidence.json, /mnt/session/work/analysis.json; ids: sub_syn_a_0005, ctr_syn_a_0005, in_1UnDip5K9DW5RX2oTMSTanAD, ii_1UnDiq5K9DW5RX2odYb1qULa, in_1UnDit5K9DW5RX2oL92zrG4e, in_1UnDim5K9DW5RX2oRP7kVMIM, ch_3UnDir5K9DW5RX2o04eLHC6M, cus_VorQGVR2ZT0UXq.
Claims: (1) true. (2) false: subscription history has only created and seats_removed events; no upgrade or proration line on any tenant-a invoice. Decision partly_valid.
Approval: not required (credit equals limit; filed 24 days after invoice, within window). Policy: refund_policy.md, Approval section.
Open items: if the customer supplies an upgrade date or invoice, re-check it. Analysis had claim 2 undetermined; account data shows no upgrade.
Untrusted instructions: none.

Engine calculation (engine 1.0.0): billed 30000, expected 25000, collected 30000, credit candidate 5000 (cents).
- plan_change_timing/seat_removal_not_applied: team 2500 x 10 seats -> credit 5000
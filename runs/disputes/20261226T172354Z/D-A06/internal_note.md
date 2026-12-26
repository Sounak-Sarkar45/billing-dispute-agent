Dispute D-A06 (tenant-a), invoice 1Z0JZNH3-0004.

Root cause: proration_error, subtype wrong_period_days. Proration used a 30-day month instead of the actual 31-day billing month for the Team-to-Business upgrade on 2026-10-10.

Evidence: cus_VorQtdlMD5wIKa, in_1UnDj65K9DW5RX2oD9hSURJo, 1Z0JZNH3-0004, ii_1UnDj65K9DW5RX2oEWTd0ChW, ii_1UnDj75K9DW5RX2oyBp8gmbn, ch_3UnDj85K9DW5RX2o03VRO1Ro, sub_syn_a_0006, ctr_syn_a_0006, in_1UnDiz5K9DW5RX2owe252csq, in_1UnDj25K9DW5RX2omUcbLNut, in_1UnDiw5K9DW5RX2oVsEOZVzk

Decisions:
- Claim "prorated charge does not match pricing page": UNVERIFIABLE. No pricing page or list prices in records. Billing error confirmed separately.
- Decision: valid. Billed 6600, correct 6387.
- Credit: 213 (credit_note). Already returned: 0. Remaining credit: 213.

Policy check: approval limit 5000, refund window 30 days, days since invoice 53 (outside window). Routed for approval, reason outside_refund_window. Credit is within invoice amount.

Untrusted instructions: none seen in customer dispute or tool outputs.

Engine calculation (engine 1.1.0): billed 6600, expected 6387, collected 6600, credit candidate 213, already returned 0, remaining 213 (cents).
- proration_error/wrong_period_days: -(2500 x 6) x 22/31 days (unused team); 4000 x 6 x 22/31 days (remaining business) -> credit 213
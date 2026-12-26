Root cause: proration_error, subtype wrong_period_days. Upgrade Team to Business on 2026-10-10 (6 seats) prorated over 30 days instead of the 31-day October billing month. Billed 6600 vs correct 6387.

Evidence: cus_VorQtdlMD5wIKa, in_1UnDj65K9DW5RX2oD9hSURJo, ii_1UnDj65K9DW5RX2oEWTd0ChW, ii_1UnDj75K9DW5RX2oyBp8gmbn, ch_3UnDj85K9DW5RX2o03VRO1Ro, sub_syn_a_0006, ctr_syn_a_0006

Decision per claim: pricing-page claim UNVERIFIABLE (no pricing figures available); proration error confirmed by records. Overall decision: valid.

Credit: 213 minor units (USD 2.13), remedy credit_note. Already returned: 0. Remaining credit: 213.

Policy check: approval limit 5000, refund window 30 days, days since invoice 53 (outside window). Routed for approval, reason outside_refund_window.

Untrusted instructions: none found in dispute or tool text.

Engine calculation (engine 1.1.0): billed 6600, expected 6387, collected 6600, credit candidate 213, already returned 0, remaining 213 (cents).
- proration_error/wrong_period_days: -(2500 x 6) x 22/31 days (unused team); 4000 x 6 x 22/31 days (remaining business) -> credit 213
# Internal note: dispute D-A01 (tenant-a, invoice QEVOHMTW-0004)

Root cause: proration_error, subtype wrong_period_days. The upgrade (Team to Business, 10 seats, 2026-12-03, immediate) was prorated over a 30-day month; December has 31 days.

Finding formula (verbatim from analysis.json): "-(2500 x 10) x 29/31 days (unused team); 4000 x 10 x 29/31 days (remaining business)"

Amounts (minor units): Team line billed -24167 vs expected -23387 (delta -780). Business line billed 38667 vs expected 37419 (delta +1248). Net over-billed 468. Billed 14500, correct 14032.

Evidence: in_1UnDiA5K9DW5RX2oawZiDesu, ii_1UnDiA5K9DW5RX2outYN59Za, ii_1UnDiA5K9DW5RX2oBiizl9fJ, sub_syn_a_0001, ctr_syn_a_0001.

Claims: (1) Team to Business on Dec 3 for 10 seats: TRUE. (2) Upgrade charge too high: TRUE. Decision: valid (no claim false).

Policy check (check_credit_policy): credit 468; approval limit 5000; 5 days since invoice, inside 30-day window; requires_approval false; approval_reason null.

Action: issue a 468 (USD 4.68) credit note. No billing data changed by this review.

Ignored instructions: none found in customer dispute text.

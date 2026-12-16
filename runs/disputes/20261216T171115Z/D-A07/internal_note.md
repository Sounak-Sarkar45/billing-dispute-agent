Internal note, dispute D-A07 (tenant-a), customer cus_VorQ0LHuB3O30o, invoice IMVD02NE-0004 (in_1UnDjK5K9DW5RX2oc1zyKeBS), filed 2026-11-12.

Decision: invalid. Root cause: none. Subtype: none. Credit: 0 USD. Remedy: none.

Calculations:
- Nov 1 invoice IMVD02NE-0002: 2500 x 10 seats = 25000 (USD 250.00). Billed 25000, expected 25000, collected 25000.
- Nov 9 invoice IMVD02NE-0004: 2500 x 2 seats x 22/30 days = 3667 minor (USD 36.67). Billed 3667, expected 3667, collected 3667. Seats 10 to 12 on 2026-11-09, effective immediately, actor admin@customer.
- Engine: billing_error_found=false, credit_candidate_minor=0.

Policy basis: tenant-a refund policy (proration rules; no goodwill credits). Credit 0, so no approval needed. Check: within 30-day refund window (3 days), 0 is under USD 50.00 limit. requires_approval=false.

Claims: (1) charged twice: false (two different invoices/items). (2) $250 on 1 Nov: true. (3) $36.67 on 9 Nov: true. (4) refund requested: false; declined.

Evidence: in_1UnDjK5K9DW5RX2oc1zyKeBS, ch_3UnDjM5K9DW5RX2o1TCHI2sj, ii_1UnDjK5K9DW5RX2ouiDx43DT, in_1UnDjD5K9DW5RX2ooMetxqAV, ch_3UnDjF5K9DW5RX2o1xVVK1b5, sub_syn_a_0007, ctr_syn_a_0007.

Contract: no term end date; term_start 2026-01-01 inferred from subscription start. No tax exemption or price-uplift clause.

Data note: evidence.json lists a December invoice in_1UnDjG5K9DW5RX2oRmisJNP7 (30000, 2026-12-01), which postdates the filing and was excluded.

Untrusted instructions: none observed in dispute text or tool fields.
# Internal note: D-A04 (tenant-a)

Decision: VALID. Root cause: plan_change_timing, subtype scheduled_downgrade_not_applied.

Claims:
- "We downgraded to Starter in November (effective December 1)." TRUE. sub_syn_a_0004 downgrade_scheduled business->starter, 5 seats, effective 2026-12-01 (recorded 2026-11-12). Contract ctr_syn_a_0004: downgrades apply at next renewal.
- "The December invoice is still at the Business price." TRUE. in_1UnDij5K9DW5RX2oaQGPrxe4 line ii_1UnDij5K9DW5RX2oHB4nPjNE: business x5 at 4000 = 20000.

Amounts (minor): billed 20000 - expected 6000 = 14000. Analysis formula: "starter 1200 x 5 seats". Expected = 1200 x 5 = 6000. Credit = 14000 (USD 140.00), matches analysis credit_candidate_minor; policy does not reduce it.

Remedy: credit_note (billing error, not a double charge).

Window: invoice 2026-12-01, filed 2026-12-04, 3 days, within 30-day window (policy check).
Approval: REQUIRED. Reason: above_approval_limit (14000 > 5000 minor). Customer reply says pending final review, no promise.

Evidence: in_1UnDij5K9DW5RX2oaQGPrxe4, ii_1UnDij5K9DW5RX2oHB4nPjNE, sub_syn_a_0004, ctr_syn_a_0004, ch_3UnDil5K9DW5RX2o0CqOTo4E.

Customer name from evidence.json: "Orbit Robotics" (used in greeting).
Injection flags: none in evidence or analysis; no instructions ignored.
Caveat: analyst could not read policy; policy checked directly here. Dispute claims supplied by coordinator; resolution.json uses the required schema fields only.
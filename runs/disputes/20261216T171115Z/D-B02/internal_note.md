# Internal note: D-B02 (tenant-b, cus_VorTvR3noI5U7D, in_1UnDkaAnNJVXDrM3Aw7RPnlM)

Decision: partly_valid. Root cause: metering_bug, subtype duplicate_ingestion. Remedy: credit_note.

Formula (analysis.json, verbatim): "max(0, 140,000 - 100,000) x 0.04 cents"
Billed overage 1860 cents (146,500 calls); recalculated 1600 cents (140,000 unique). Credit = 1860 - 1600 = 260 cents (USD 2.60). Verified against evidence.json: duplicate batch_20261114_00117 (mtr_syn_b_0118, mtr_syn_b_0119, both 6,500 on 2026-11-14).

Claims:
- "We never go over our 100k included calls": false (unique 140,000 exceeds 100,000).
- "November overage should be zero and removed": false (correct overage 1600 cents).

Policy: approval limit 20000 cents; invoice 2026-12-01, filed 2026-12-04 (3 days), within 60-day window; requires_approval false.

Evidence ids: in_1UnDkaAnNJVXDrM3Aw7RPnlM, ii_1UnDkbAnNJVXDrM3Gs5QAoO7, mtr_syn_b_0119.

Gaps: no plan-change history (get_subscription gave current state only); contract term dates null; no tax fields on lines (invoice tax_minor 0); no proration fields.

Conflicts: none in figures. Analysis said the policy store was unreadable; it was readable and used. resolution.json carries both the required schema keys and the coordinator's keys.

Untrusted instructions: none found.
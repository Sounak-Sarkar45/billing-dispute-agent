# Internal note: D-A01 (tenant-a, invoice QEVOHMTW-0004 / in_1UnDiA5K9DW5RX2oawZiDesu)

**Root cause:** proration_error, subtype wrong_period_days. Confirmed independently.

**Formula (verbatim from analysis.json):** Expected unused-team line: -(2500 x 10) x 29/31 = -23387; expected remaining-business line: 4000 x 10 x 29/31 = 37419; expected total 14032. Billed used a 30-day month (billed_formula_30: -24167 and 38667), total 14500. Net over-billing 468.

**Inputs:** team 2500 and business 4000 minor per seat per month; seats 10; remaining_days 29; days_in_billing_month 31 (December 2026, per policy). Billed lines: -24167 and 38667 (both match 29/30). Expected lines: -23387 and 37419.

**Checks:** Billed 14500 vs expected 14032. Credit 468 = over-billed amount (1248 on Business line minus 780 on Team credit). Collected 14500 equals total (ch_3UnDiC5K9DW5RX2o0GEUY5Uw).

**Policy:** credit 468 is below the USD 50.00 limit (5000). Filed 2026-12-08, 5 days after invoice: within the 30-day window. requires_approval = false, approval_reason = null. Remedy credit_note.

**Decision:** valid. Claim 1 (Team to Business on Dec 3, 10 seats): true. Claim 2 (upgrade charge higher than expected): true.

**Evidence:** in_1UnDiA5K9DW5RX2oawZiDesu, ii_1UnDiA5K9DW5RX2outYN59Za, ii_1UnDiA5K9DW5RX2oBiizl9fJ, ch_3UnDiC5K9DW5RX2o0GEUY5Uw, sub_syn_a_0001, ctr_syn_a_0001.

**Untrusted instructions:** none found in evidence or analysis (untrusted_instructions_seen empty). Analysis contract_notes said the policy store was unreadable; it was read successfully here.

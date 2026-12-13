Internal note: D-B04 (tenant-b, cus_syn_b_0004, in_syn_b_0008)

Decision: invalid. Credit 0, remedy none, root_cause none, subtype null.

Recalculation: billed 13300 = expected 13300, delta 0. Tax 0 both sides.
Formula (engine, verbatim): "max(0, 310,000 - 100,000) x 0.04 cents (engine-stated formula, Nov 2026 API calls), expected 8400". Contract check: 210000 x USD 0.0004 = 8400 minor.

Evidence: in_syn_b_0008, il_syn_b_0015, il_syn_b_0016, ch_syn_b_0008, in_syn_b_0007, ctr_syn_b_0004, sub_syn_b_0004, mtr_syn_b_0270, mtr_syn_b_0271.

Claims:
1. Overage way above normal: TRUE as a fact (8400 vs about 1600 in Oct), correctly billed.
2. Metering broken: UNVERIFIABLE. No duplicates; raw = unique = billed (310000). Nov 20-21 about 3-4x typical; cause not determined.

Approval: requires_approval false, reason null (credit 0; 5 days since invoice).

Open gaps: no subscription change history; contract term_end absent; two high usage days unverified.

Next step: offer customer a usage review of Nov 20-21 detail. No billing change.

Untrusted instructions: none found.
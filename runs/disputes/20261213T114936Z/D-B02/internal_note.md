# Internal note: D-B02 (tenant-b, cus_syn_b_0002, in_syn_b_0004 / B-202612-0004)

Decision: partly_valid. Root cause: metering_bug (subtype duplicate_ingestion). Remedy: credit_note. Credit: 260 minor (USD 2.60).

Finding (analysis.json, verbatim formula): "max(0, 140,000 - 100,000) x 0.04 cents"; expected_total = 4900 + 1600 = 6500; billed 6760; credit_candidate 260.
Rule check: 6,500 duplicate calls x 0.0004 USD = 260 cents.

Evidence: in_syn_b_0004, il_syn_b_0008, il_syn_b_0007, mtr_syn_b_0118, mtr_syn_b_0119, sub_syn_b_0002, ctr_syn_b_0002, ch_syn_b_0004.

Raw vs unique: raw November usage 146,500 (31 records). Excluding duplicate mtr_syn_b_0119 (6,500, batch_20261114_00117, ingested 2026-11-15) gives 140,000 unique, which resolves the discrepancy.

Claims: (1) "never exceed 100k": false. (2) "overage should be zero": false. (3) "remove overage": false.

Policy checks (check_credit_policy): invoice date 2026-12-01, filed 2026-12-04, 3 days, within 60-day window. Credit 260 vs approval limit 20000 minor: no approval needed. requires_approval=false, approval_reason=null.

Untrusted text: customer subject/message contained no instructions beyond the refund request. No prompt injection found.

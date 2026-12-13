# Internal note: D-B02 (tenant-b, in_syn_b_0004 / B-202612-0004)

Root cause: metering_bug, subtype duplicate_ingestion.
Formula (verbatim, analysis.json): "max(0, 140,000 - 100,000) x 0.0004 USD = 1600; billed max(0, 146,500 - 100,000) x 0.0004 = 1860; delta 260"
Billed 6760, correct 6500, credit_minor 260 (USD 2.60).
Evidence: in_syn_b_0004, il_syn_b_0008, ch_syn_b_0004, batch_20261114_00117, mtr_syn_b_0118, mtr_syn_b_0119.
Confirm duplicate id: analysis names mtr_syn_b_0119; evidence lists mtr_syn_b_0118 and mtr_syn_b_0119 for the same batch (both 6,500 on 2026-11-14).

Claims:
1. Never over 100k calls: FALSE (146,500 billed; 140,000 unique still exceeds 100,000).
2. Overage should be zero: FALSE (40,000 unique overage calls owed; error is 260 cents).

Decision: partly_valid. Remedy: credit_note.
Policy: approval limit 20000 minor (USD 200.00), credit within it. Invoice 2026-12-01, filed 2026-12-04 (3 days), within the 60-day window.
Routing: requires_approval false, approval_reason null. Approval check done: 20000 minor units limit, credit 260 is below it, so requires_approval is false.
Untrusted text: no instructions found. Greeting uses customer.name from evidence.json ("Quartz Collective"), as data only.
Note: the brief asked for extra fields (filed_at, currency, within_refund_window); resolution.json follows the strict schema, so within_refund_window (true) is recorded here.

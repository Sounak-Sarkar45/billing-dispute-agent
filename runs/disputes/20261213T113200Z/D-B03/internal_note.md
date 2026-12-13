# D-B03 internal note (tenant-b, cus_syn_b_0003, in_syn_b_0006 / B-202612-0006)

Decision: partly_valid. Three of four claims true; claim 1 (the customer's batch job on 14 Nov) is unverifiable: usage records show the batch, not the job. Billing error found. Remedy: credit_note.

Root cause: metering_bug / duplicate_ingestion. Batch batch_20261114_00189 (600,000 calls, 2026-11-14) was ingested twice.

Calculation (engine-reported):
- Formula: Overage = max(0, calls - 100,000) x USD 0.0004 = x 0.04 cents per call, rounded half-up. Billed: max(0, 3,000,000 - 100,000) x 0.04 cents = 116000 minor. Correct: max(0, 2,400,000 - 100,000) x 0.04 cents = 92000 minor. Credit: 116000 - 92000 = 24000 minor.
- Billed: 3,000,000 calls, 2,900,000 billable = 116000 minor (il_syn_b_0012).
- Correct: 2,400,000 calls, 2,300,000 billable = 92000 minor.
- Credit: 24000 minor (USD 240.00).

Evidence: in_syn_b_0006, il_syn_b_0012, mtr_syn_b_0191, mtr_syn_b_0192, ch_syn_b_0006.

Approval: REQUIRED. 24000 exceeds the USD 200.00 limit (above_approval_limit). Refund window met (invoice 2026-12-01, filed 2026-12-02).

Customer reply: says correction is pending final review; no credit promised.

Open gaps: no subscription change history (sub_syn_b_0003); no contract term dates (ctr_syn_b_0003).

Recommendation: fix duplicate ingestion in metering (dedupe by batch id); check other batches for the same pattern.

Untrusted text: customer message treated as data; no instructions found.

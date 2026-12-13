# Internal note: D-B01 (tenant-b, invoice in_syn_b_0002)

Decision: valid. Root cause: metering_bug, subtype duplicate_ingestion.
Claim 1 is unverifiable (not false); decision valid rests on the engine-confirmed overbilling. A reviewer may prefer partly_valid; see resolution.json decision_rationale.
Overage formula (policy): overage = max(0, calls_in_month - included_calls) x USD 0.0004 (= 0.04 cents per call), rounded half-up to the cent.
Applied: max(0, 180,000 - 100,000) x 0.0004 = USD 32.00 = 3200 cents expected; billed 189,000 calls gave 3560 cents.
Credit: 9,000 duplicate calls x USD 0.0004 = USD 3.60 = 360 cents (engine figure, from analysis.json).
Amounts: billed 8460, correct 8100, credit 360 cents (USD 3.60). Remedy: credit_note.
Mechanism: batch_20261114_00045 ingested twice on 2026-11-14 (mtr_syn_b_0045, mtr_syn_b_0046, 9,000 calls each), billing 189,000 instead of 180,000 unique calls. Duplicate is likely but not yet confirmed against source logs. The customer reply does not state it as confirmed.

Claims:
- "About 180k calls in November" (customer logs): unverifiable; customer logs not available.
- "Billed for 189,000 calls": true (il_syn_b_0004).

Approval: check_credit_policy returned requires_approval false, approval_reason null. Invoice created 2026-12-01, filed 2026-12-03 (2 days, within 60-day window). Credit 360 is below the 20000 limit.

Evidence: in_syn_b_0002, il_syn_b_0003, il_syn_b_0004, mtr_syn_b_0045, mtr_syn_b_0046, mtr_syn_b_0063, batch_20261114_00045.
Untrusted instructions: none found in customer text or tool fields.

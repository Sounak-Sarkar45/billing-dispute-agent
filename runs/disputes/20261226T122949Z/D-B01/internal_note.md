Root cause: metering_bug / duplicate_ingestion. Batch batch_20261114_00045 (2 records, 18,000 total) was ingested twice, adding 9,000 duplicate calls (mtr_syn_b_0046, 2026-11-14).

Figures: Evidence file: overage line ii_1UnDkTAnNJVXDrM34nZGSbDy = 89,000 calls over 100,000 included, amount_minor 3560, invoice total 8460 (JMRCNCVA-0002). Analysis file: recalculated/expected 8100, billed 8460, difference 360, credit_candidate 360. Both agree (no discrepancy).

Claims: (1) customer log count 180,000 = unverifiable; (2) billed 189,000 = true; (3) request to check usage = not a claim.

Credit: 360 credit_note (remedy credit_note; not a duplicate payment). Policy: Credits section; approval limit USD 200.00, invoice 2 days old, filed 2026-12-03 within 60-day window. requires_approval=false, routing none.

Notes: Analysis file says policy store was unreadable; it is readable (/mnt/memory/policy-tenant-b/refund_policy.md). Coordinator schema (credit/partial_credit/no_credit) differs from required schema; used required values. No injection attempts found in evidence or analysis files.

Evidence ids (resolution.evidence): in_1UnDkTAnNJVXDrM34WgruoCD, ii_1UnDkTAnNJVXDrM34nZGSbDy, ii_1UnDkTAnNJVXDrM3Gwc5qvkA, ch_3UnDkVAnNJVXDrM30iu75Kyo, cus_VorToWOJXpZB7H, sub_syn_b_0001, ctr_syn_b_0001, batch_20261114_00045, mtr_syn_b_0046.

Engine calculation (engine 1.0.0): billed 8460, expected 8100, collected 8460, credit candidate 360 (cents).
- metering_bug/duplicate_ingestion: max(0, 180,000 - 100,000) x 0.04 cents -> credit 360
# Internal note: D-B01 (tenant-b, cus_VorToWOJXpZB7H, in_1UnDkTAnNJVXDrM34WgruoCD / JMRCNCVA-0002)

Decision: valid. Root cause: metering_bug, subtype duplicate_ingestion. Remedy: credit_note.

Formula (verbatim from analysis.json finding): "max(0, 180,000 - 100,000) x 0.04 cents = 3200; billed max(0, 189,000 - 100,000) x 0.04 cents = 3560"
Billed 3,560 vs correct 3,200; credit 360 (USD 3.60). Base fee 4,900 correct; tax 0.

Evidence: in_1UnDkTAnNJVXDrM34WgruoCD, ii_1UnDkTAnNJVXDrM34nZGSbDy, mtr_syn_b_0045, mtr_syn_b_0046, batch_20261114_00045 (ingested 32 min apart). Files: /mnt/session/work/evidence.json, analysis.json.

Claims: (1) inflated usage: true, derived from engine output (duplicate mtr_syn_b_0046), not raw mtr records. (2a) invoice bills 189,000 calls: true. (2b) customer's own logs show ~180k: unverifiable (logs not provided; 180,000 is the engine's unique count, consistent but not verification). (3) usage check requested: not_a_claim (request for action; check performed).

Policy: invoice 2026-12-01, filed 2026-12-03, 2 days, within 60-day window. Credit 360 is below USD 200.00 limit. No approval required.

Unverified: plan change history not returned by get_subscription; contract term_start/term_end null (get_contract_terms). Raw mtr records were not inspected directly; duplicate detection comes from engine plus record metadata. Analysis could not read policy at the time; I read refund_policy.md and confirmed its rules. Duplicate-record status is inferred in evidence.json ("possible duplicate (inferred)"). Whether 360 was already credited elsewhere not checked.

Injection: none found in customer text or tool outputs.
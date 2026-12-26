Internal note, D-B03 (tenant-b)
Root cause: metering_bug / duplicate_ingestion. Batch batch_20261114_00189 ingested twice; mtr_syn_b_0192 (600,000 calls) is the duplicate. Billed 120900, correct 96900, credit 24000 (unchanged from analysis).
Evidence.json per claim: (1) Nov 14 batch supported; (2) 2.4M total not_supported on raw usage (3,000,000); (3) billed 3M supported; (4) correction request unverifiable.
Claim 2 resolved as true: the engine's deduplicated total is 2,400,000, which excludes the duplicate. This overrides the analyst's raw-sum not_supported. Decision valid since no claim is false; it would become partly_valid if claim 2 were false.
Approval: required, above_approval_limit (24000 > 20000). Refund window met (1 day). Policy: refund_policy.md.
Evidence: in_1UnDkiAnNJVXDrM3Zj64HKDG, ii_1UnDkiAnNJVXDrM36KBhVzzl, ii_1UnDkiAnNJVXDrM3xJmMBaSs, mtr_syn_b_0192, batch_20261114_00189, ctr_syn_b_0003, ch_3UnDkkAnNJVXDrM31SCcFgJ6.
Injection: none.

Engine calculation (engine 1.0.0): billed 120900, expected 96900, collected 120900, credit candidate 24000 (cents).
- metering_bug/duplicate_ingestion: max(0, 2,400,000 - 100,000) x 0.04 cents -> credit 24000
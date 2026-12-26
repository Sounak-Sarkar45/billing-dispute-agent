Internal note, D-B06 (tenant-b)
Root cause: metering_bug / period_boundary. Invoice VBEMPHQY-0002 (in_1UnDl6AnNJVXDrM3Lk6Ku4pD) billed 262,000 Nov calls; 250,000 are dated in November. Extra 12,000 = mtr_syn_b_0425 (dated 2026-12-01, batch_20261201_00422, ingested 2026-12-02), outside the end-exclusive period.
Evidence: cus_VorTzJsLsxU95l, in_1UnDl6AnNJVXDrM3Lk6Ku4pD, ii_1UnDl6AnNJVXDrM3DIQwC7q0, mtr_syn_b_0395, mtr_syn_b_0424, mtr_syn_b_0425, batch_20261201_00422, ctr_syn_b_0006.
Claims: (1) dashboard 250,000 = unverifiable (no dashboard access; records total 250,000). (2) invoice 262,000 and difference = true.
Decision: valid. Billed 11380 vs correct 10900 (tool totals). Credit 480 (USD 4.80), remedy credit_note; tool reported line delta 6480 vs 6000.
Policy: refund_policy.md (credits equal over-billed amount; approval limit USD 200.00; 60-day window). Check_credit_policy: within limit, 3 days since invoice, requires_approval=false. No approval routing.
Ignored instructions: none. No prompt-injection attempts.
Open items: none for approval. Ensure contract term ctr_syn_b_0006 (usage belongs to UTC day) is enforced in metering fix; the invoice was created 2026-12-01 yet includes a record ingested 2026-12-02, worth a metering review.

Engine calculation (engine 1.0.0): billed 11380, expected 10900, collected 11380, credit candidate 480 (cents).
- metering_bug/period_boundary: max(0, 250,000 - 100,000) x 0.04 cents -> credit 480
Internal note, D-B02 (tenant-b)

Root cause: metering_bug / duplicate_ingestion. Batch batch_20261114_00117 was ingested twice on 2026-11-14 (6,500 duplicate calls). Unique usage 140,000 vs 146,500 billed; included 100,000.

Figures: overage line billed 1860, correct 1600, credit 260 (credit_note). Invoice total 6760 paid in full.

Claim: "overage should be zero and be removed" = FALSE (unique usage still exceeds included allowance). Decision: partly_valid.

Policy basis: credit equals over-billed amount; within USD 200.00 approval limit; filed 3 days after invoice (60-day window). requires_approval=false.

Evidence ids: in_1UnDkaAnNJVXDrM3Aw7RPnlM, ii_1UnDkbAnNJVXDrM3Gs5QAoO7, mtr_syn_b_0119, mtr_syn_b_0136 (outside billed period, excluded), cus_VorTvR3noI5U7D, ctr_syn_b_0002, sub_syn_b_0002, ch_3UnDkcAnNJVXDrM30O6CZKOH.

Open items: none for approval. Source conflict: coordinator notification requested different resolution.json fields and decision values (credit_partial/route_for_review); files written per the subagent schema (valid/partly_valid/invalid, credit_note). No untrusted instructions detected.

Engine calculation (engine 1.0.0): billed 6760, expected 6500, collected 6760, credit candidate 260 (cents).
- metering_bug/duplicate_ingestion: max(0, 140,000 - 100,000) x 0.04 cents -> credit 260
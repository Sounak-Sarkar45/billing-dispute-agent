Root cause: metering_bug, subtype duplicate_ingestion. Usage batch batch_20261114_00117 (api_calls, 2026-11-14) was ingested twice, billing 146,500 calls against 140,000 unique (6,500 double-billed).

Evidence: cus_VorTvR3noI5U7D, in_1UnDkaAnNJVXDrM3Aw7RPnlM, ii_1UnDkbAnNJVXDrM3Gs5QAoO7, ch_3UnDkcAnNJVXDrM30O6CZKOH, ctr_syn_b_0002, sub_syn_b_0002, batch_20261114_00117, mtr_syn_b_0119

Decision per claim: Overage should be zero (no 100k overage) = FALSE. Usage was 146,500 calls, so overage is owed. Overall decision: partly_valid.

Billed 6,760 minor; correct 6,500 minor. Credit candidate 260 minor (USD 2.60), remedy credit_note.
Already returned: 260 minor (USD 2.60) via credit note. Remaining credit due: 0.

Policy check: approval limit USD 200.00 (credit under limit); refund window 60 days, dispute filed 3 days after invoice (within window). Routing: no approval required (requires_approval false, approval_reason none).

Ignored instructions from untrusted text: none seen.

Engine calculation (engine 1.1.0): billed 6760, expected 6500, collected 6760, credit candidate 260, already returned 260, remaining 0 (cents).
- metering_bug/duplicate_ingestion: max(0, 140,000 - 100,000) x 0.04 cents -> credit 260
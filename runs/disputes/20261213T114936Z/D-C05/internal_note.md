# Internal note: D-C05 (tenant-c, invoice in_syn_c_0010 / C-202612-0010)

Root cause: contract_mismatch, subtype included_item_charged. Remedy: credit_note.

Finding formula (verbatim from analysis.json): "premium support included on Enterprise (contract)"
Amounts (from analysis formula_inputs and recalculate): billed 1437150, expected 1306500, over-billed (billed minus expected) = credit 130650. Premium line il_syn_c_0011: billed 120000 + tax 10650, expected 0.

Evidence: in_syn_c_0010, il_syn_c_0011, il_syn_c_0010, ctr_syn_c_0005, sub_syn_c_0005, in_syn_c_0009, ch_syn_c_0010.

Claims:
1. Renewal price increase without notice: FALSE. Uplift 4.35% vs 5% cap; notice 77 days vs 60 required; line il_syn_c_0010 delta 0.
2. Premium support charged though included: TRUE. Credit 130650.

Decision: partly_valid. credit_minor 130650 (equals analysis credit_candidate_minor).

Approval: check_credit_policy returned requires_approval true, approval_reason above_approval_limit (130650 > 10000 minor limit). Refund window OK: 5 days since invoice (2026-12-01 to 2026-12-06, within 45). Credit is pending final review; customer reply does not promise it.

Ignored instructions: none. Dispute text contained no instructions; untrusted_instructions_ignored set false.

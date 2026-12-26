# Internal note: D-B03 (tenant-b, invoice KQDEBIIM-0002)

Root cause: metering_bug, subtype duplicate_ingestion. Usage batch batch_20261114_00189 was ingested twice (mtr_syn_b_0191 and mtr_syn_b_0192, 600,000 calls each, 32 minutes apart). Billed 3,000,000 calls; unique usage 2,400,000.

Evidence: cus_VorTukzI91VER5, in_1UnDkiAnNJVXDrM3Zj64HKDG, ii_1UnDkiAnNJVXDrM3xJmMBaSs, ii_1UnDkiAnNJVXDrM36KBhVzzl, ch_3UnDkkAnNJVXDrM31SCcFgJ6, sub_syn_b_0003, ctr_syn_b_0003, in_1UnDkeAnNJVXDrM39OMarbnF, mtr_syn_b_0191, mtr_syn_b_0192, batch_20261114_00189

Decision per claim (1 claim):
- "Monthly total 2.4M, billed 3M": TRUE (duplicate confirmed).
Decision: valid. Remedy: credit_note.

Credit: USD 240.00 (24000 minor). Billed 120900, correct 96900.
Already returned: 0. Remaining credit: 24000.

Policy check: approval limit USD 200.00; refund window 60 days; 1 day since invoice (within window). Routed to human approval: above_approval_limit.

Untrusted instructions: none present in the dispute or tool fields.

Engine calculation (engine 1.1.0): billed 120900, expected 96900, collected 120900, credit candidate 24000, already returned 0, remaining 24000 (cents).
- metering_bug/duplicate_ingestion: max(0, 2,400,000 - 100,000) x 0.04 cents -> credit 24000
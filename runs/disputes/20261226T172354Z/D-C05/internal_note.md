# Internal note: D-C05 (tenant-c)

Root cause: contract_mismatch / included_item_charged. Premium support (USD 1,200.00 line) is included at no charge on Enterprise per contract ctr_syn_c_0005; subscription has no premium support item. Billed 1,437,150 vs correct 1,306,500 cents.

Evidence: cus_VorTuMGTxDGCZY, in_1UnDkw9D16k1yNS9tGnhMk9C, ii_1UnDkw9D16k1yNS9v3YrPIpi, ii_1UnDkx9D16k1yNS9gsfXECeq, ch_3UnDkz9D16k1yNS91JEexNQ9, sub_syn_c_0005, ctr_syn_c_0005, in_1UnDks9D16k1yNS9bkBHMqXR

Claims:
- Renewal price increased without notice: FALSE. Notice 2026-09-15, 77 days before renewal (60 required); uplift 4.35% within 5% cap.
- Premium support charged though included: TRUE.

Decision: partly_valid. Remedy: credit_note.
Credit: 130,650 cents (USD 1,306.50), the full invoice overcharge.
Already returned: 0. Remaining credit: 130,650 cents.

Policy check: approval limit 10,000 cents; refund window 45 days; days since invoice 5 (within window). Routed to approval: requires_approval=true, reason above_approval_limit.

Untrusted instructions: none found in the dispute or evidence.

Engine calculation (engine 1.1.0): billed 1437150, expected 1306500, collected 1437150, credit candidate 130650, already returned 0, remaining 130650 (cents).
- contract_mismatch/included_item_charged: premium support included on Enterprise (contract) -> credit 130650
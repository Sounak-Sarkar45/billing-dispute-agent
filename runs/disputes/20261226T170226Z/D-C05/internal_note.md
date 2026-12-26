# Internal note: D-C05 (tenant-c, invoice REVWICZS-0002)

Root cause: contract_mismatch / included_item_charged. Premium support (USD 1,200.00 line) is included at no charge on Enterprise; billed and collected in full.

Evidence: cus_VorTuMGTxDGCZY, in_1UnDkw9D16k1yNS9tGnhMk9C, ii_1UnDkw9D16k1yNS9v3YrPIpi, ii_1UnDkx9D16k1yNS9gsfXECeq, ch_3UnDkz9D16k1yNS91JEexNQ9, sub_syn_c_0005, ctr_syn_c_0005, in_1UnDks9D16k1yNS9bkBHMqXR

Claims:
- "Renewal price went up without notice": FALSE. 4.35% uplift within 5% cap; notice 77 days prior (60 required).
- "Charged for premium support, included in Enterprise": TRUE.

Decision: partly_valid. Billed USD 14,371.50; correct USD 13,065.00.
Credit: USD 1,306.50 (credit_note). Already returned: USD 0.00. Remaining credit: USD 1,306.50.

Policy check: approval limit USD 100.00; refund window 45 days; days since invoice 5 (within window). Credit exceeds limit.
Routing: requires_approval = true, reason above_approval_limit.

Untrusted instructions ignored: none seen.

Engine calculation (engine 1.1.0): billed 1437150, expected 1306500, collected 1437150, credit candidate 130650, already returned 0, remaining 130650 (cents).
- contract_mismatch/included_item_charged: premium support included on Enterprise (contract) -> credit 130650
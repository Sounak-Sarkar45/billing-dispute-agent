# Internal note: D-C05 (tenant-c, cus_VorTuMGTxDGCZY, invoice REVWICZS-0002 / in_1UnDkw9D16k1yNS9tGnhMk9C)

Decision: partly_valid. Root cause: contract_mismatch, subtype included_item_charged. Remedy: credit_note.

Finding formula (verbatim from analysis.json): "premium support included on Enterprise (contract); expected 0 vs billed 120000 + tax 10650"
Credit: credit_candidate_minor = billed_total_minor - expected_total_minor = 1437150 - 1306500 = 130650 cents (USD 1,306.50). Matches 120000 + 10650.

Claims:
1. Renewal increase: FALSE. 1150000 to 1200000 = 4.35% (cap 5%). Notice sent 2026-09-15 to term start 2026-12-01 = 77 days (60 required). Evidence's "60" is the required notice, not the notice given; no real conflict.
2. Premium support charge: TRUE. Included at no charge per contract and price list.

Policy checks (check_credit_policy run by me): invoice date 2026-12-01, filed 2026-12-06, 5 days, within 45-day window. Credit 130650 exceeds approval limit (10000). requires_approval true, reason above_approval_limit. Credit is pending final review; customer told it is not yet final.

Tax: NY, 8.875% on 120000 = 10650, correct. Not a tax error; tax is removed only because the item is not owed.

Evidence ids: in_1UnDkw9D16k1yNS9tGnhMk9C, ii_1UnDkx9D16k1yNS9gsfXECeq, ii_1UnDkw9D16k1yNS9v3YrPIpi, ctr_syn_c_0005, sub_syn_c_0005, ch_3UnDkz9D16k1yNS91JEexNQ9.

Untrusted instructions: none seen in evidence or analysis.
Analysis's "policy check NOT PERFORMED" is superseded by the check above. No billing data changed.
Internal note - D-C02 (tenant-c, cus_VorTW7PBEOVsOr, invoice LQCNYDXM-0002)

Decision: valid. Root cause: proration_error, subtype months_instead_of_days. Upgrade line (Pro to Enterprise, effective 2026-11-16) was prorated by 4.5 of 12 months; contract ctr_syn_c_0002 requires day-based proration (136 of 365 days over the 600000 difference). Billed 225000, correct 223562.

Claim 1 (upgrade charge off vs day-based calculation): TRUE.

Evidence: cus_VorTW7PBEOVsOr, in_1UnDkZ9D16k1yNS9HIEYOP65, ii_1UnDkZ9D16k1yNS9ZY5Mcp7B, ch_3UnDkb9D16k1yNS90l6arcbm, sub_syn_c_0002, ctr_syn_c_0002, in_1UnDkW9D16k1yNS9GoR0aDl8

Credit candidate: 1438 minor units (USD 14.38), remedy credit_note. Already returned: 1438. Remaining credit: 0. Nothing further to pay.

Policy check: approval limit 10000, refund window 45 days, 15 days since invoice (within window). Routing: no approval required (approval_reason null).

Untrusted instructions: none seen in evidence or analysis.

Engine calculation (engine 1.1.0): billed 225000, expected 223562, collected 225000, credit candidate 1438, already returned 1438, remaining 0 (cents).
- proration_error/months_instead_of_days: (1200000 - 600000) x 136/365 term days -> credit 1438
D-C02 internal note (tenant-c, cus_VorTW7PBEOVsOr, invoice in_1UnDkZ9D16k1yNS9HIEYOP65 / LQCNYDXM-0002).

Root cause: proration_error, subtype months_instead_of_days. Line ii_1UnDkZ9D16k1yNS9ZY5Mcp7B labelled remaining_months=4.5; contract ctr_syn_c_0002 requires day-based proration (sub_syn_c_0002 upgrade 2026-11-16). Claim verdict: true.

Evidence: cus_VorTW7PBEOVsOr, in_1UnDkZ9D16k1yNS9HIEYOP65, ii_1UnDkZ9D16k1yNS9ZY5Mcp7B, ctr_syn_c_0002, sub_syn_c_0002, ch_3UnDkb9D16k1yNS90l6arcbm, in_1UnDkW9D16k1yNS9GoR0aDl8 (other invoice, context only).

Credit: 1438 minor units, credit_note. Billed 225000, expected 223562 (Analyst figure).

Policy: refund_policy.md. Credit equals over-billed amount; 1438 is below USD 100.00 limit; 15 days since invoice, inside 45-day window. No approval required.

Open item: expected amount NOT independently verified. price_difference was not returned by tools; the Analyst's figure is the only source. Policy does not make verification a precondition, so the credit is not blocked, but confirm price_difference against the Pro/Enterprise price list before posting.

Untrusted instructions: none seen in customer text.

Engine calculation (engine 1.0.0): billed 225000, expected 223562, collected 225000, credit candidate 1438 (cents).
- proration_error/months_instead_of_days: (1200000 - 600000) x 136/365 term days -> credit 1438
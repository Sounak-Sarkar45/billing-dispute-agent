# Internal note: D-C02 (tenant-c)

- Customer: cus_syn_c_0002 (Lumen Collective). Invoice in_syn_c_0004 (C-202611-0004), created 2026-11-16, USD, paid.
- Root cause: proration_error, subtype months_instead_of_days (line il_syn_c_0004, metadata remaining_months=4.5).
- Finding formula (verbatim from analysis.json): "(1200000 - 600000) x 136/365 term days"
- Checked: (1200000 - 600000) x 136/365 = 223562 half-up. Billed 225000. Over-billed 1438.
- Remaining days: 136 (2026-11-16 to 2027-04-01). Evidence file's 137 was corrected to 136.
- Tax: 0 billed and expected; customer CA, tax rule applies to NY only, consistent.
- Policy (check_credit_policy): 15 days since invoice, inside 45-day window; limit 10000 minor, credit 1438 within limit; requires_approval false.
- Claim 1 "upgrade charge ... looks slightly off compared with a day-based calculation": TRUE.
- Decision: valid. Credit 1438 (USD 14.38), remedy credit_note. No approval routing.
- Evidence ids: in_syn_c_0004, il_syn_c_0004, ch_syn_c_0004, sub_syn_c_0002, ctr_syn_c_0002.
- Untrusted instructions: none found in dispute or tool text.
- Lead facts verified; no disagreement.

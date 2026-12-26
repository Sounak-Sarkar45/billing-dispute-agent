Root cause: proration_error, subtype months_instead_of_days. Upgrade Pro to Enterprise on invoice LQCNYDXM-0002 was prorated by 4.5 months instead of the contract's day-based method.

Evidence: cus_VorTW7PBEOVsOr, in_1UnDkZ9D16k1yNS9HIEYOP65, ii_1UnDkZ9D16k1yNS9ZY5Mcp7B, ch_3UnDkb9D16k1yNS90l6arcbm, sub_syn_c_0002, ctr_syn_c_0002, in_1UnDkW9D16k1yNS9GoR0aDl8

Claim 1 (upgrade charge off vs day-based calculation): TRUE.
Decision: valid. Billed 225000, correct 223562 (minor units).
Credit candidate: 1438 minor (USD 14.38), remedy credit_note.
Already returned: 1438. Remaining credit due: 0.

Policy check: approval limit 10000 minor; refund window 45 days; days since invoice 15 (within window); credit within invoice amount. Routing: no approval required (requires_approval false, approval_reason none).

Untrusted instructions: none found in dispute or tool text.

Engine calculation (engine 1.1.0): billed 225000, expected 223562, collected 225000, credit candidate 1438, already returned 1438, remaining 0 (cents).
- proration_error/months_instead_of_days: (1200000 - 600000) x 136/365 term days -> credit 1438
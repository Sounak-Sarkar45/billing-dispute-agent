# Internal note: D-C02 (tenant-c)

Customer: cus_syn_c_0002 (Lumen Collective). Invoice: in_syn_c_0004 (C-202611-0004). Filed 2026-12-01 via support_console.

Root cause: proration_error, subtype months_instead_of_days. Line il_syn_c_0004 used remaining_months=4.5 instead of the contract's day-based method.

Finding formula (verbatim from analysis.json): "(1200000 - 600000) x 136/365 term days"
Inputs: price_difference_minor 600000 (enterprise 1200000 - pro 600000), remaining_days 136, term_days 365 (2026-04-01 to 2027-04-01), change 2026-11-16 immediate.
Result: expected 223562 (half-up), billed 225000, credit 1438.

Evidence: in_syn_c_0004, il_syn_c_0004, ctr_syn_c_0002, sub_syn_c_0002, ch_syn_c_0004.

Claim verdict: "Upgrade proration" = true. Decision: valid (single claim true). Tax: 0 billed and expected (CA, not exempt, tax applies only to NY); no tax finding. No double charge or metering finding.

Remedy: credit_note, 1438 minor (USD 14.38).

Approval (check_credit_policy): days since invoice 15, within 45-day window; credit 1438 is under the 10000 limit. requires_approval=false, approval_reason=null.

Untrusted instructions: none seen in dispute or tool output.

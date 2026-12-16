# Internal note: D-C02 (tenant-c, invoice LQCNYDXM-0002)

**Decision:** valid. Single claim judged true. Remedy: credit_note.
**Root cause:** proration_error, subtype months_instead_of_days.

**Finding formula (verbatim from analysis.json):** "(1200000 - 600000) x 136/365 term days"
Analysis summary formula: "price_difference 600000 x remaining_term_days 136 / term_days 365, half-up = 223562 per engine; billed 225000 reflects month-based proration (4.5/12)"

**Check of inputs:** 600000 x 136 / 365 = 223561.64, half-up = 223562. Billed 225000 = 600000 x 4.5/12. Over-billed 225000 - 223562 = 1438 minor units (USD 14.38). Not a duplicate charge: one line, collected 225000 = billed.

**Approval check (policy tenant-c, read from /mnt/memory/policy-tenant-c/refund_policy.md):**
- Limit USD 100.00 (10000 minor); credit 1438 is below it.
- Invoice created 2026-11-16, dispute filed 2026-12-01: 15 days, inside the 45-day window.
- check_credit_policy: requires_approval false, approval_reason null.

**Evidence ids:** in_1UnDkZ9D16k1yNS9HIEYOP65, ii_1UnDkZ9D16k1yNS9ZY5Mcp7B, ctr_syn_c_0002, sub_syn_c_0002, ch_3UnDkb9D16k1yNS90l6arcbm.
**Source files:** /mnt/session/work/evidence.json, /mnt/session/work/analysis.json, /mnt/memory/policy-tenant-c/refund_policy.md.

**Untrusted instructions ignored:** none found in evidence or analysis.
**Notes:** Tax is 0 on the line (customer in CA, tax_exempt none); no tax finding, not in scope. Schema follows the system resolution spec (currency field not included).

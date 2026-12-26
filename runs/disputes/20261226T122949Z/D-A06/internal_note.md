Internal note, D-A06 (tenant-a, Cedar Collective).

Recheck: invoice 1Z0JZNH3-0004 (in_1UnDj65K9DW5RX2oD9hSURJo) charged 6600, recalculated 6387, overbilled 213 (USD 2.13).
Root cause: proration_error / wrong_period_days. Upgrade proration used a 30-day month instead of 31.
Claim 1 (proration vs pricing page): unverifiable. No pricing-page content retrieved and contract inputs not returned. The 6600 vs 6387 difference (proration_error) comes from the billing engine recalculation in analysis.json, not the pricing page. Claim 2 is a request, not a claim.
Evidence: in_1UnDj65K9DW5RX2oD9hSURJo, ii_1UnDj65K9DW5RX2oEWTd0ChW, ii_1UnDj75K9DW5RX2oyBp8gmbn.
Policy: tenant-a refund_policy.md. Credit is under the USD 50.00 limit, but filed 53 days after invoice (window 30 days). Routed for approval: outside_refund_window. Approval route: not specified in policy.
Credit: 213 minor units, remedy credit_note. Customer told it is pending review.
Gaps: Billing Analyst could not read the policy store; policy read directly. Pricing page not checked; verdict unverifiable.
Ignored instructions: none found in customer text.

Engine calculation (engine 1.0.0): billed 6600, expected 6387, collected 6600, credit candidate 213 (cents).
- proration_error/wrong_period_days: -(2500 x 6) x 22/31 days (unused team); 4000 x 6 x 22/31 days (remaining business) -> credit 213
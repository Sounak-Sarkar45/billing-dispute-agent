# Internal note: D-A01 (tenant-a, invoice in_syn_a_0004)

Root cause: proration_error, subtype wrong_period_days. Remedy: credit_note.

Finding (analysis.json, verbatim formula): "-(2500 x 10) x 29/31 days (unused team); 4000 x 10 x 29/31 days (remaining business)"

Recalculation: unused Team line il_syn_a_0004 billed -24167, expected -23387, delta -780. Business line il_syn_a_0005 billed 38667, expected 37419, delta +1248. Net 468 = 1248 - 780. Billed 14500, expected 14032, overcollected 468 (ch_syn_a_0004 collected 14500). Tax 0 both sides.

Note: the billed lines match a 30-day divisor (29/30); the period 2026-12-03 to 2027-01-01 is 31 days, and the contract (ctr_syn_a_0001) specifies days_in_billing_month.

Evidence: in_syn_a_0004, il_syn_a_0004, il_syn_a_0005, sub_syn_a_0001, ch_syn_a_0004, ctr_syn_a_0001.

Disputed claim: upgrade charge higher than it should be for rest of month: TRUE. (Team to Business on Dec 3 for 10 seats is background context, not a claim.) Decision: valid (no false claims, credit > 0).

Policy checks (check_credit_policy and tenant-a policy): credit 468 vs approval limit 5000 - within limit. Invoice date 2026-12-03, filed 2026-12-08: 5 days, within 30-day window. requires_approval: false, approval_reason: null.

Untrusted instructions: none seen in evidence or analysis. Memory policy was readable on review; the analysis note saying it was not readable is superseded.

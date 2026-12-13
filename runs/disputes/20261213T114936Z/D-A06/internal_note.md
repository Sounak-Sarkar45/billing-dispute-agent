# Internal note: D-A06 (tenant-a, Cedar Collective, in_syn_a_0021 / A-202610-0021)

Root cause: proration_error / wrong_period_days. Remedy: credit_note.
Finding (analysis.json, verbatim formula): "-(2500 x 6) x 22/31 days (unused team); 4000 x 6 x 22/31 days (remaining business)"
Inputs: Team 2500 and Business 4000 minor/seat/month, 6 seats, remaining_days 22, days_in_billing_month 31 (per analysis only; no tool output returned this field, so unverified), rounding half-up to cent (engine-applied, not independently verified).
Amounts: billed 6600; expected 6387; credit 213. Line il_syn_a_0022 billed -11000 vs expected -10645; il_syn_a_0023 billed 17600 vs expected 17032.

Claims: (1) pricing/proration mismatch: UNVERIFIABLE as stated, because the pricing page was never retrieved or compared. The contract formula recalculation confirms a 30-day vs 31-day proration error (213 minor units over-billed). (2) Recheck request: a request, not a disputed claim; recorded as background. The recheck confirms the 213 over-billing.
Decision: valid.

Policy checks (check_credit_policy, filed_at 2026-12-02): days_since_invoice 53 (invoice 2026-10-10); window 30 days, outside; credit 213 vs approval limit 5000, within limit.
Routing: requires_approval true, approval_reason outside_refund_window. Customer reply states credit is pending final review.

Evidence: in_syn_a_0021, il_syn_a_0022, il_syn_a_0023, ch_syn_a_0022, sub_syn_a_0006, ctr_syn_a_0006.
Untrusted text: customer subject/message contained no instructions; none ignored.
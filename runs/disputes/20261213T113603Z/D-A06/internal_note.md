# Internal note: D-A06 (tenant-a, cus_syn_a_0006, in_syn_a_0021)

Decision: valid. Claim (prorated October upgrade charge does not match pricing) verified TRUE.

Root cause: proration_error, subtype wrong_period_days (analysis primary_root_cause).
Analysis formula (verbatim): "-(2500 x 6) x 22/31 days (unused team); 4000 x 6 x 22/31 days (remaining business)"
Inputs: remaining_days 22; billing month days 31 (October) per analysis; list prices team 2500, business 4000 (minor, x6 seats).
Billed: 6600 (lines il_syn_a_0022 -11000, il_syn_a_0023 +17600; these equal 22/30 of list amounts, consistent with a 30-day divisor).
Correct: 6387 (analysis expected_total_minor). Credit: 213 = analysis credit_candidate_minor, not changed. Remedy: credit_note.

Caveat: days_in_billing_month is not returned by any tool; 31 is taken from the October calendar. Cross-check by the reviewer is still advisable.

Approval: check_credit_policy returned requires_approval=true, reason outside_refund_window (53 days since invoice 2026-10-10; window 30 days; filed 2026-12-02). Amount 213 is below the USD 50.00 limit, so the limit is not the trigger. Route to manual review; customer told credit is pending.

Evidence: in_syn_a_0021, il_syn_a_0022, il_syn_a_0023, ch_syn_a_0022, sub_syn_a_0006, ctr_syn_a_0006.
Untrusted text: customer message is a recheck request only; no instructions to ignore.
Pricing page not checked (no tool access).

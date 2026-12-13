# Internal note: D-A01 (tenant-a, cus_syn_a_0001, in_syn_a_0004 / A-202612-0004)

Decision: valid. Root cause: proration_error, subtype wrong_period_days. Remedy: credit_note.

Only substantive claim ("upgrade charge higher than it should be"): TRUE. The "moved from Team to Business" statement is context, and "Can you check it?" is a request, not a billing claim.

Finding formula (verbatim from analysis.json): "-(2500 x 10) x 29/31 days (unused team); 4000 x 10 x 29/31 days (remaining business)"

Inputs: team 2500 and business 4000 per seat per month, 10 seats, 29 remaining days, 31-day month expected vs 30 billed. Upgrade effective 2026-12-03.

Line deltas: il_syn_a_0004 (Team credit) -780 (billed -24167, expected -23387); il_syn_a_0005 (Business charge) +1248 (billed 38667, expected 37419). Net 468. Billed 14500, expected 14032.

Credit: 468 minor (USD 4.68). Approval check (policy and check_credit_policy): limit 5000, credit within limit; filed 2026-12-08, 5 days after invoice, window 30 days; requires_approval false, approval_reason null.

Caveat: contract days_in_billing_month is not returned by any tool. The policy text and calendar month (December 2026 = 31 days) settle the denominator.

Evidence ids: in_syn_a_0004, il_syn_a_0004, il_syn_a_0005, sub_syn_a_0001, ch_syn_a_0004, ctr_syn_a_0001.

Untrusted instructions: none found in customer claims or tool fields.

# Internal note: D-A04 (tenant-a, invoice in_syn_a_0014 / A-202612-0014)

Decision: valid. Both claims true.
Root cause: plan_change_timing, subtype scheduled_downgrade_not_applied.
Formula: billed 20000 (business 4000 x 5 seats) minus correct 6000 (starter 1200 x 5 seats) = credit 14000
Finding formula (analysis.json, verbatim): "starter 1200 x 5 seats"
Billed: 20000 (business 4000 x 5 seats). Correct: 6000. Credit: 14000 (credit_note).

Claims:
- Downgrade to Starter effective 2026-12-01: TRUE (sub_syn_a_0004 downgrade_scheduled 2026-11-12; ctr_syn_a_0004 next-renewal rule).
- Still billed at Business price: TRUE (il_syn_a_0015; ch_syn_a_0015 collected 20000).

Approval: requires_approval true, reason above_approval_limit (14000 > 5000 limit, per check_credit_policy). Window OK: 3 days since invoice (2026-12-01 to 2026-12-04), within 30 days.
Action: route to a person for final review before issuing credit note. Customer told credit is pending review.

Evidence: in_syn_a_0014, il_syn_a_0015, sub_syn_a_0004, ctr_syn_a_0004, ch_syn_a_0015.
Note: get_contract_terms returned no plan or term fields; contract ctr_syn_a_0004 used only for downgrade timing rule.
Untrusted instructions: none observed in dispute or tool results.
Schema note: resolution.json follows the operator-specified field names, not the field list in the coordinator message.
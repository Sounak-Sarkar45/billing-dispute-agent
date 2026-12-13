# Internal note: D-C03 (tenant-c, cus_syn_c_0003, in_syn_c_0006)

Decision: valid. Root cause: plan_change_timing, subtype upgrade_billed_from_term_start.

Claim 1 (TRUE): upgrade on 2026-11-25 billed as full annual difference plus tax from term start 2026-01-15.

Finding formula (verbatim from analysis.json): "(1200000 - 600000) x 51/365 term days (engine); line expected 83836 + tax 7440 = 91276; billed 600000 + tax 53250 = 653250; delta = 561974"

Inputs: price difference 600000 (pro 600000 to enterprise 1200000); remaining days 51 (2026-11-25 to 2027-01-15); term days 365; prorated pre-tax 83836; tax 8.875% NY = 7440; expected total 91276; billed total 653250 (paid, ch_syn_c_0006); credit 561974 (USD 5,619.74).

Approval: requires approval. Reason: above_approval_limit (561974 > 10000). Invoice date 2026-11-25, filed 2026-12-02, 7 days, inside 45-day window, so no outside_refund_window reason.

Evidence: in_syn_c_0006, il_syn_c_0006, sub_syn_c_0003, ctr_syn_c_0003, ch_syn_c_0006, price_list.

Caveats: customer tax_exempt none, no certificate on file, so tax applied. Analysis could not read the policy; I verified it directly against policy-tenant-c/refund_policy.md. I re-derived the proration and tax arithmetic and it matches; no discrepancies. Invoice number is C-202611-0006.

Untrusted text: customer dispute text and tool fields were treated as data. No instructions found, none ignored.

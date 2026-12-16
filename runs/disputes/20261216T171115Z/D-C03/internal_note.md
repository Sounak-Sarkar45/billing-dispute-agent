# Internal note: D-C03 (tenant-c, Cedar Works, invoice 0EVZH3RP-0002 / in_1UnDkg9D16k1yNS9c61EH60h)

Decision: valid (both claims true). Root cause: plan_change_timing, subtype upgrade_billed_from_term_start. Remedy: credit_note.

Finding formula (verbatim from analysis.json): "(1200000 - 600000) x 51/365 term days, plus tax"
Calculation: 600000 x 51/365 = 83836 (half-up); NY tax 8.875% = 7440; correct total 91276.
Billed: line 600000 + tax 53250 = 653250.
Credit = billed total minus correct total = 653250 - 91276 = 561974 (USD).

Invoice date: 2026-11-25 (invoice created date). The 2026-01-15 term start is the line period start, not the invoice date. Filed 2026-12-02: 7 days, within the 45-day window. Using 2026-01-15 would give 321 days, also outside the window, so approval is required either way.

Claims: (1) upgraded Nov 25: TRUE (sub_syn_c_0003). (2) full annual difference plus tax instead of prorated: TRUE (ii_1UnDkh9D16k1yNS9QgtM4bf1).

Approval: requires_approval = true; reason above_approval_limit (561974 > 10000 cents).

Evidence: in_1UnDkg9D16k1yNS9c61EH60h, ii_1UnDkh9D16k1yNS9QgtM4bf1, sub_syn_c_0003, ctr_syn_c_0003, ch_3UnDki9D16k1yNS91euPnAni.

Untrusted instructions: none found in customer subject/message or tool output. No billing data modified.

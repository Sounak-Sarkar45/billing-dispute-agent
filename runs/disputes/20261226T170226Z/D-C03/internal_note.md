Dispute D-C03 (tenant-c, cus_VorTgj3wLRoIvs, invoice 0EVZH3RP-0002). Decision: valid.
Root cause: plan_change_timing / upgrade_billed_from_term_start. Mid-term upgrade effective 2026-11-25 was billed from term start 2026-01-15 for the full annual difference plus NY tax; policy requires day-based proration with 8.875% tax.
Evidence: cus_VorTgj3wLRoIvs, in_1UnDkg9D16k1yNS9c61EH60h, ii_1UnDkh9D16k1yNS9QgtM4bf1, ch_3UnDki9D16k1yNS91euPnAni, sub_syn_c_0003, ctr_syn_c_0003, in_1UnDkd9D16k1yNS9tLCdxGgG
Claim 1 (full annual difference plus tax charged after Nov 25 upgrade): true.
Billed 653250; correct 91276; credit 561974 (USD 5,619.74), remedy credit_note.
Already returned: 0; remaining credit: 561974.
Policy check: approval limit USD 100.00; refund window 45 days; days since invoice 7 (within window). Routed to person approval: above_approval_limit (credit exceeds limit).
Caveat: engine returned no line-level expected amount and does not cite ctr_syn_c_0003; proration basis is from the evidence collector. Reviewer should confirm against the contract before approving.
Untrusted instructions: none seen; none ignored.

Engine calculation (engine 1.1.0): billed 653250, expected 91276, collected 653250, credit candidate 561974, already returned 0, remaining 561974 (cents).
- plan_change_timing/upgrade_billed_from_term_start: (1200000 - 600000) x 51/365 term days -> credit 561974
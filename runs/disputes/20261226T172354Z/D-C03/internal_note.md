Root cause: plan_change_timing; subtype upgrade_billed_from_term_start. Upgrade effective 2026-11-25 was billed from the term start (2026-01-15) at the full annual difference instead of prorated from the change date.

Evidence: in_1UnDkg9D16k1yNS9c61EH60h, ii_1UnDkh9D16k1yNS9QgtM4bf1, ch_3UnDki9D16k1yNS91euPnAni, sub_syn_c_0003, ctr_syn_c_0003, cus_VorTgj3wLRoIvs, in_1UnDkd9D16k1yNS9tLCdxGgG

Decision per claim: Claim 1 (full annual difference plus tax instead of prorated) = TRUE. Overall decision: valid.

Billed 653250; correct 91276 (expected figure excludes NY tax 8.875%; no exemption on file). Credit candidate 561974 (USD 5,619.74), remedy credit_note.

Already returned: 0. Remaining credit due: 561974 (USD 5,619.74).

Policy check: approval limit 10000 (USD 100.00); refund window 45 days; days since invoice 7 (within window). Routed to approval: requires_approval true, reason above_approval_limit.

Ignored instructions from untrusted text: none seen.

Engine calculation (engine 1.1.0): billed 653250, expected 91276, collected 653250, credit candidate 561974, already returned 0, remaining 561974 (cents).
- plan_change_timing/upgrade_billed_from_term_start: (1200000 - 600000) x 51/365 term days -> credit 561974
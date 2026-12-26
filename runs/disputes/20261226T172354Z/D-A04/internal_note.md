# Internal note: D-A04 (tenant-a)

Root cause: plan_change_timing. Subtype: scheduled_downgrade_not_applied.
Scheduled downgrade (Business to Starter, 5 seats, effective 2026-12-01, signed 2026-11-12) was not applied; December invoice 5DVY3DUJ-0003 billed 5 seats at Business rate (4000/seat, 20000 total).

Evidence: in_1UnDij5K9DW5RX2oaQGPrxe4, ii_1UnDij5K9DW5RX2oHB4nPjNE, ch_3UnDil5K9DW5RX2o0CqOTo4E, sub_syn_a_0004, ctr_syn_a_0004, in_1UnDic5K9DW5RX2ovoMn8bnk, in_1UnDig5K9DW5RX2oidlm59xK, cus_VorQIJzMZqAOJ9

Claim 1 (downgrade not applied on December invoice): TRUE.
Decision: valid. Billed 20000, correct 6000, credit 14000 (remedy: credit_note).
Already returned: 0. Remaining credit: 14000.

Policy check: approval limit 5000, refund window 30 days, days since invoice 3 (within window). Credit exceeds approval limit, so requires_approval = true, reason above_approval_limit. Routed to human approval.

Ignored untrusted instructions: none seen.

Engine calculation (engine 1.1.0): billed 20000, expected 6000, collected 20000, credit candidate 14000, already returned 0, remaining 14000 (cents).
- plan_change_timing/scheduled_downgrade_not_applied: starter 1200 x 5 seats -> credit 14000
Root cause: plan_change_timing (subtype scheduled_downgrade_not_applied).

Decision: valid. Claim 1 (Business-to-Starter downgrade effective 2026-12-01 not applied; December billed at Business): TRUE.

Credit: 14000 minor units (USD 140.00), remedy credit_note. Billed 20000, correct 6000. Already returned: 0. Remaining credit due: 14000.

Policy check: approval limit 5000 minor units (USD 50.00); refund window 30 days; 3 days since invoice (within window). Routed for approval: requires_approval true, reason above_approval_limit.

Evidence: cus_VorQIJzMZqAOJ9, in_1UnDij5K9DW5RX2oaQGPrxe4, ii_1UnDij5K9DW5RX2oHB4nPjNE, ch_3UnDil5K9DW5RX2o0CqOTo4E, sub_syn_a_0004, ctr_syn_a_0004, in_1UnDic5K9DW5RX2ovoMn8bnk, in_1UnDig5K9DW5RX2oidlm59xK

Note for reviewer: evidence.json states no Starter unit price appears in any tool result, while the analysis formula uses starter 1200 x 5 seats. The analysis figure was used as instructed; please verify the Starter price before approval.

Untrusted instructions ignored: none found in dispute or tool text.

Engine calculation (engine 1.1.0): billed 20000, expected 6000, collected 20000, credit candidate 14000, already returned 0, remaining 14000 (cents).
- plan_change_timing/scheduled_downgrade_not_applied: starter 1200 x 5 seats -> credit 14000
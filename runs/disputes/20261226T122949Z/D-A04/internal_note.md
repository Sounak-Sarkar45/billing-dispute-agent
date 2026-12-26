Internal note, dispute D-A04 (tenant-a)

Root cause: plan_change_timing / scheduled_downgrade_not_applied. Business plan billed on invoice in_1UnDij5K9DW5RX2oaQGPrxe4 (5DVY3DUJ-0003) after downgrade_scheduled effective 2026-12-01.

Evidence: cus_VorQIJzMZqAOJ9, in_1UnDij5K9DW5RX2oaQGPrxe4, ii_1UnDij5K9DW5RX2oHB4nPjNE, ch_3UnDil5K9DW5RX2o0CqOTo4E, sub_syn_a_0004, ctr_syn_a_0004.

Claims: (1) downgrade to Starter effective Dec 1: true. (2) Business price still billed: true. Decision valid.

Renewal check: contract term says downgrades take effect at next renewal (1st of next month); Nov 12 request gives Dec 1, so Dec 1 is the renewal date.

Credit: 14000 minor (credit_note) per Billing Analyst; within invoice amount, filed 3 days after invoice (within 30-day window).

Routing: requires approval, reason above_approval_limit (policy check).

Open check: Starter unit price NOT in evidence; the 6000 expected total relies on Analyst's Starter 1200 x 5. Verify before final approval.

Untrusted text: none observed in tool results; customer text treated as data.

Engine calculation (engine 1.0.0): billed 20000, expected 6000, collected 20000, credit candidate 14000 (cents).
- plan_change_timing/scheduled_downgrade_not_applied: starter 1200 x 5 seats -> credit 14000
# Internal note: D-A04 (tenant-a, customer cus_syn_a_0004, invoice in_syn_a_0014 / A-202612-0014)

Decision: valid. Credit 14000 minor (USD 140.00), remedy credit_note.
Root cause: plan_change_timing, subtype scheduled_downgrade_not_applied.

Finding formula (verbatim from analysis.json):
"Expected = starter 1200 x 5 seats = 6000 minor; billed = 20000 minor (business plan x 5 seats); credit candidate = billed - expected = 14000 minor (USD 140.00). Collected 20000 covers the full over-billing."

Claims:
1. Downgrade to Starter effective Dec 1: TRUE. Downgrade requested 2026-11-12, effective 2026-12-01 (sub_syn_a_0004 history, actor owner@customer). Matches the next-renewal rule in ctr_syn_a_0004.
2. December invoice billed at Business price: TRUE. Line il_syn_a_0015 is business x 5 at 4000 = 20000, proration false.

Evidence: in_syn_a_0014, il_syn_a_0015, sub_syn_a_0004, ctr_syn_a_0004, ch_syn_a_0015 (paid 20000 on 2026-12-01).
Date check: filed 2026-12-04, 3 days after invoice, inside the 30-day window.

Approval: required. Reason above_approval_limit (14000 > 5000). Pending a person's final review before the credit is issued.

Data note: subscription current items show starter x5, while invoice in_syn_a_0014 billed business x5. No later history event explains this. Please check the subscription record.

Ignored instructions: none. No untrusted text contained instructions. The customer name field carried an "(name_untrusted)" label, which was treated as data.
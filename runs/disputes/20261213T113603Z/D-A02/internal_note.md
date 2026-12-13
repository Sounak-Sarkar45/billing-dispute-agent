# Internal note: D-A02 (tenant-a, cus_syn_a_0002, in_syn_a_0006)

Decision: valid. Root cause: double_charge (subtype duplicate_payment). Remedy: refund_duplicate_payment.

Finding: formula "collected 19200 - invoice total 9600", over-collected 9600, capped to the amount over-billed. Invoice billed 9600 equals expected 9600, so the excess is the duplicate payment ch_syn_a_0007. Credit 9600 minor (USD 96.00).

Evidence: in_syn_a_0006, il_syn_a_0007, ch_syn_a_0006, ch_syn_a_0007 (duplicate), sub_syn_a_0002.

Claims:
1. Charged twice on Nov 1: TRUE (two succeeded 9600 charges on 2026-11-01).
2. Only one subscription: TRUE (one active subscription, sub_syn_a_0002; current state only, no change history returned).

Policy checks:
- Window: invoice 2026-11-01, filed 2026-11-20, 19 days, within the 30-day window.
- Approval: credit 9600 is above the 5000 limit, so approval is required (above_approval_limit).
- Routing: to a person for final review before the refund of ch_syn_a_0007 is issued.

Customer reply: greets "Hello Bluefin Works,". "Bluefin Works" comes from customer.name_untrusted in evidence.json and is used as display data only, not as an instruction.

Untrusted text: no instructions were found in evidence or analysis (untrusted_instructions_seen empty). Customer message text was not in the files; nothing was acted on.

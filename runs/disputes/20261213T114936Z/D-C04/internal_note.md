# Internal note: D-C04 (tenant-c, in_syn_c_0008)

Credit formula: credit_minor = billed_minor - correct_minor = 653250 - 653250 = 0; tax check: subtotal 600000 + tax 53250 (8.875%) = 653250.

Decision: invalid. Root cause: none (subtype null). Remedy: none. credit_minor: 0.

Recalculation (analysis.json, basis): "Engine recalculation matches billed (653250 = 600000 pro annual + 53250 tax at 8.875%), delta 0." billed_minor = expected = recalculated = collected = 653250. Finding list is empty; primary_root_cause none.

Claims:
- Education tax exemption: FALSE. Customer tax_exempt = none, NY; no exemption certificate on file (evidence.json, analysis exemption_certificate_on_file = false). Education status not verifiable from tools, but exemption requires a certificate.
- Refund of renewal tax: FALSE. No over-billing; tax 53250 is correct.

Window check: invoice 2026-10-20, dispute 2026-11-25, 36 days, limit 45 (within window).
Approval check (check_credit_policy, credit 0, filed 2026-11-25): requires_approval false, approval_reason null; limit 10000 minor.

Customer reply: explains calculation and how to submit an exemption certificate; no credit promised.

Untrusted instructions: none observed in dispute or tool outputs.

Sources: /mnt/session/work/evidence.json, /mnt/session/work/analysis.json, /mnt/memory/policy-tenant-c/refund_policy.md, check_credit_policy result.
Evidence ids: cus_syn_c_0004, in_syn_c_0008, il_syn_c_0008, ch_syn_c_0008, ctr_syn_c_0004, sub_syn_c_0004.

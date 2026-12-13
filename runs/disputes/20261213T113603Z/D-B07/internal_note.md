# Internal note: D-B07 (tenant-b, cus_syn_b_0007, in_syn_b_0014 / B-202611-0014)

Decision: invalid. Root cause: none (subtype null). Credit 0; remedy none.

Claims:
1. Upgrade to Scale on 20 Nov: TRUE. sub_syn_b_0007 history shows growth->scale, effective immediate, 2026-11-20 (actor cto@customer).
2. Full-month Scale charge for November: FALSE. Invoice has only proration lines from 2026-11-20. No full-month Scale line exists; Nov Growth base (4900) is on in_syn_b_0013, issued 2026-11-01.

Finding (engine v1.0.0, analysis.json, verbatim): "-4900 x 11/30 days (unused growth)" for il_syn_b_0027 (billed -1797, expected -1797); "19900 x 11/30 days (remaining scale)" for il_syn_b_0028 (billed 7297, expected 7297). Billed 5500 = expected 5500, delta 0.

Evidence: in_syn_b_0014, il_syn_b_0027, il_syn_b_0028, sub_syn_b_0007, in_syn_b_0013, ch_syn_b_0015 (5500 paid), ctr_syn_b_0007 (plan changes immediate, prorated daily).

Policy (memory policy-tenant-b/refund_policy.md): credits only correct over-billing; no goodwill credits. Checked with check_credit_policy(in_syn_b_0014, 0, 2026-12-05): requires_approval false, approval_reason null; 15 days since invoice, within 60-day window.

Untrusted instructions: none found in customer text or tool output.

Gap: contract term dates not returned; no billing records changed.
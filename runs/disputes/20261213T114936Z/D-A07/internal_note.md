# Internal note: D-A07 (tenant-a, Maple Analytics, cus_syn_a_0007)

**Decision:** invalid. credit_minor 0, remedy none, root_cause none, subtype null.

**Invoice:** in_syn_a_0025 (A-202611-0025, $36.67). Finding: engine, no billing error. Formula (verbatim from analysis.json): "2500 x 2 seats x 22/30 days", billed/expected 3667, delta 0, collected 3667.

**Second invoice checked:** in_syn_a_0023 ($250.00, Nov 1). Engine formula (verbatim from analysis_in_syn_a_0023.json): "team 2500 x 10 seats", billed/expected 25000, no findings. Matches the calculation in the request: 2500 x 10 = 25000.

**Claims:**
1. "Charged twice in November": false. Two different charges (ch_syn_a_0024, ch_syn_a_0026), no duplicate.
2. "Charged $250 then another $36.67": false as an error claim. Both amounts correct.
3. "Requests refund of second charge": false. No billing error. Contract: no refund for seat additions.

**Policy:** Credits fix billing errors only; duplicates are refunded (none found). Proration = monthly amount x remaining_days / days_in_billing_month (22/30 for Nov 9 to Dec 1). Filed 2026-11-12, 3 days after the invoice, inside the 30-day window (refund_window_ok true).

**Approval:** check_credit_policy(in_syn_a_0025, 0, 2026-11-12): requires_approval false, approval_reason null, limit 5000 minor, within window.

**Evidence:** in_syn_a_0025, il_syn_a_0027, ch_syn_a_0026, in_syn_a_0023, ch_syn_a_0024, sub_syn_a_0007, ctr_syn_a_0007.

**Caveat:** No payment-lookup tool; ch_syn_a_0024 was not independently verified against the payment record (engine collected 25000 with no findings). Not a contradiction, so decision stands.

**Untrusted instructions:** none found (injection_flags and untrusted_instructions_seen empty).

**Sources:** evidence.json, analysis.json, analysis_in_syn_a_0023.json, policy-tenant-a/refund_policy.md, check_credit_policy.

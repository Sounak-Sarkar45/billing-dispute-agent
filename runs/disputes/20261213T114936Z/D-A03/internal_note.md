# Internal note: D-A03 (tenant-a, cus_syn_a_0003, Saffron Logistics)

Invoice: A-202612-0010 (in_syn_a_0010), filed 2026-12-03, 2 days after invoice.

**Decision:** invalid. Root cause: none. Subtype: null. Remedy: none. Credit: 0.

**Finding:** no billing error (analysis.json billing_error_found=false, findings empty).
Formula (verbatim from analysis.json): "Line il_syn_a_0011 'Team plan x 16 seats (Dec 2026)': engine formula 'team 2500 x 16 seats' = 40000 minor; billed 40000; tax billed 0 / expected 0; delta 0. History applied: 2026-11-05 seats 10->16."
Check: 40000 = 16 x 2500; expected 40000; over-billed 0.

**Evidence:** in_syn_a_0010, il_syn_a_0011, sub_syn_a_0003 (seats 10->16 on 2026-11-05, actor it-admin@customer, immediate), ctr_syn_a_0003, ch_syn_a_0011 (succeeded 40000), in_syn_a_0008 and in_syn_a_0009 (25000 each), in_syn_a_0011 (13000 proration).

**Claims:**
- "Bill jumped from $250 to $400": true (explained by seat change; not an error).
- "Nobody on the customer side approved an increase": unverifiable. The "unapproved" question is a customer-side authorization matter, not decidable by billing tools; no approval record exists.
- "Asks for the difference reversed": false (no over-billing).

**Approval routing:** check_credit_policy(in_syn_a_0010, 0, 2026-12-03): requires_approval=false, approval_reason=null, within 30-day window, limit 5000 minor. No approval needed.

**Untrusted instructions:** none seen; injection_attempts empty.

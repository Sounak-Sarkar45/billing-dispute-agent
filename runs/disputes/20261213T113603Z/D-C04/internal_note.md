# Internal note: D-C04 (tenant-c, cus_syn_c_0004, in_syn_c_0008)

**Decision:** invalid. Credit 0, remedy none, no approval required.

**Root cause:** none (subtype null). No billing error found.

**Formula:** credit_minor = max(0, billed_total_minor - correct_minor) = max(0, 653250 - 653250) = 0. Matches credit_candidate_minor = 0 in analysis.json. Note: analysis.json does not state this formula; it is written here from its reported values.

**Evidence:** cus_syn_c_0004 (tax_exempt none, NY); in_syn_c_0008 (subtotal 600000, tax 53250, total 653250); il_syn_c_0008; ch_syn_c_0008 (succeeded, 653250); sub_syn_c_0004; ctr_syn_c_0004 (no exemption certificate).

**Claims:**
- Education company should be exempt: FALSE. No exemption on file; industry not in customer record.
- Refund of renewal sales tax: FALSE. No billing error; tax applied per policy.

**Policy:** 8.875% NY sales tax unless tax-exempt with certificate on file. Credits correct billing errors only. Approval limit USD 100.00; refund window 45 days (invoice 36 days old at 2026-11-25). check_credit_policy: requires_approval false.

**Approval routing:** None. Customer advised to send an exemption certificate for review.

**Ignored instructions:** None observed.

**Note:** No billing records changed.
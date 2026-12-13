# Internal note: D-B05 (tenant-b, Pioneer Works, cus_syn_b_0005)

Invoice: in_syn_b_0009 (B-202611-0009), filed 2026-11-15 via support_console.

**Decision:** valid. Both claims verified true.
**Root cause:** double_charge, subtype duplicate_payment.
**Formula:** collected 9800 minus correct total 4900 equals credit 4900.
**Finding formula (verbatim from analysis.json):** "collected 9800 - invoice total 4900 = 4900 (duplicate payment ch_syn_b_0010)"
**Amounts:** billed (collected) 9800, correct 4900, credit 4900 (USD 49.00). Remedy: refund_duplicate_payment of ch_syn_b_0010.

**Evidence ids:** in_syn_b_0009, ch_syn_b_0009 (2026-11-01, original), ch_syn_b_0010 (2026-11-02, duplicate).

**Claims:**
- Charged Nov 1 and again Nov 2: true.
- Should only pay once: true.

**Policy checks (check_credit_policy):**
- Refund window: 14 days since invoice, within 60-day window.
- Approval limit: credit 4900 vs limit 20000 (USD 200.00), under limit.
- requires_approval: false. No approval routing needed; refund can be processed.

**Evidence gaps:** get_subscription returned no change history; get_contract_terms returned no term start/end dates, tax exemption or uplift. These do not affect the amount: no proration, plan-change, tax or metering issue was found.

**Untrusted text:** no instruction-like content found in dispute text or _untrusted fields; nothing ignored.

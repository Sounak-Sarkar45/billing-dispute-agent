# Internal note: D-B01 (tenant-b, invoice in_syn_b_0002 / B-202612-0002)

**Decision:** valid. Root cause metering_bug, subtype duplicate_ingestion. Remedy credit_note.

**Finding (analysis.json, verbatim formula):** "max(0, 180,000 - 100,000) x 0.04 cents"
- Duplicate: batch_20261114_00045 ingested twice (mtr_syn_b_0045, mtr_syn_b_0046, 9,000 calls each). 9,000 x USD 0.0004 = USD 3.60.
- Billed 8460 vs engine-expected 8100 minor units. Line il_syn_b_0004 billed 3560 vs expected 3200. Credit = 360 (matches analysis credit_candidate_minor).

**Claims:**
1. ~180k calls per customer logs: unverifiable (no customer logs; billing-side unique count 180,000 is consistent).
2. Billed 189,000 calls: true (il_syn_b_0004 metadata calls_billed 189000).
3. Usage be checked: true (duplicate batch found).

**Policy checks (check_credit_policy):** credit 360 vs approval limit 20000 minor (USD 200.00): within. Days since invoice 2 (filed 2026-12-03, invoice 2026-12-01): within 60-day window. Credit within invoice amount. Goodwill: none issued. requires_approval false, approval_reason null.

**Evidence:** in_syn_b_0002, il_syn_b_0004, mtr_syn_b_0045, mtr_syn_b_0046, ch_syn_b_0002, sub_syn_b_0001, ctr_syn_b_0001.

**Evidence gaps and effect:**
- No plan-change history (get_subscription returns current items and start 2026-01-01 only). Could matter only if a different included allowance applied in November, which would change the credit amount. Nothing in the evidence suggests this; the invoice applied 100,000 included. Not verified.
- No contract term dates (null). Not needed for this calculation; the contract's overage and UTC-day rules were applied as stated.
- No line-level tax/proration fields. Invoice tax is 0 and the base fee matches the price list (4900); no proration is on the disputed line. Not expected to change the decision.
- mtr_syn_b_0063 (2026-12-01, 5,286 calls) is excluded from November under the UTC-day rule. It belongs to December usage. Does not change the decision.
- Engine diagnose_dispute returned no contract_notes. Figures are engine outputs, not independently recalculated.

None of these gaps changes the decision (credit > 0, no false claims). They leave the amount unconfirmed against plan history.

**Untrusted instructions:** none found in tool outputs.
# Internal note: D-B05 (tenant-b, cus_VorTdTGC4K5gp6, Pioneer Works)

Decision: valid. Root cause: double_charge (subtype duplicate_payment). Remedy: refund_duplicate_payment. Credit: 4900 (USD 49.00). requires_approval: false (approval_reason null).

Formula (verbatim from analysis.json): "collected 9800 - invoice total 4900". Invoice total 4900 is correct; only the second charge is over-collection.

Evidence: in_1UnDktAnNJVXDrM3b79egwI3 (invoice U4OAL7JA-0001), ch_3UnDkwAnNJVXDrM31mI05Do7 (4900, 2026-11-01), ch_3UnDkwAnNJVXDrM304RYwMvl (4900, 2026-11-02, duplicate).

Claims: (1) charged Nov 1 and Nov 2 for same invoice: TRUE. (2) should only pay once: TRUE.

Refund status: ch_3UnDkwAnNJVXDrM304RYwMvl already shows amount_refunded_minor 4900 in evidence.json (no refund object returned). The duplicate appears already refunded. Do not issue a second refund. Credit amount left at 4900 as instructed, since the evidence does not prove a different amount. Ops should confirm the refund in the payment processor, because the refund is inferred from a single field.

Approval check (check_credit_policy): credit 4900 under approval limit 20000; 14 days since invoice, within 60-day window; requires_approval false.

Data gaps: no subscription change history with effective dates; no contract term dates; line-level tax and proration not returned (tax_minor null on lines); invoice tax_minor is 0.

Prompt injection: none seen in evidence or analysis (untrusted_instructions_seen empty).

Note: resolution.json uses the field names in the original task spec. The coordinator's message listed different keys (currency, duplicate_payment_ids, refund_already_recorded, filed_at, evidence_refs); the refund-recorded fact is stated here and in summary.

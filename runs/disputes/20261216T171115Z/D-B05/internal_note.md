# Internal note: D-B05 (tenant-b)

Decision: valid. Root cause: double_charge (subtype duplicate_payment). Remedy: refund_duplicate_payment of ch_3UnDkwAnNJVXDrM304RYwMvl; the customer reply states it as being refunded.

Before the reply goes out: confirm no refund has already been issued for ch_3UnDkwAnNJVXDrM304RYwMvl (unverified item).

Billed means collected: 9800. Formula (analysis.json, verbatim): "Collected 9800 minus invoice total 4900 = overcollected 4900 = credit_candidate_minor 4900."

Claims: all TRUE. Payments ch_3UnDkwAnNJVXDrM31mI05Do7 (2026-11-01) and ch_3UnDkwAnNJVXDrM304RYwMvl (2026-11-02), 4900 each. Invoice recalculated at 4900; no billing-line error.

Evidence: in_1UnDktAnNJVXDrM3b79egwI3, ch_3UnDkwAnNJVXDrM31mI05Do7, ch_3UnDkwAnNJVXDrM304RYwMvl.

Policy check: credit 4900 vs limit 20000 (not above); 14 days since invoice, inside 60-day window. requires_approval=false.

Caveats:
- Refunds: none found, but the engine does not report refunds reliably.
- Reconciliation: invoice amount_paid_minor 4900 vs payments 9800.
- Gaps: no plan-change history; no contract term dates (growth plan inferred, inference).
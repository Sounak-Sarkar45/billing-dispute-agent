Internal note - Dispute D-B05 (tenant-b)

Root cause: double_charge / duplicate_payment (analysis finding, remedy refund_duplicate_payment).
Formula (verbatim from analysis.json): "collected 9800 - invoice total 4900"  => credit 4900 minor (USD 49.00).

Evidence: in_syn_b_0009, ch_syn_b_0009 (2026-11-01, 4900), ch_syn_b_0010 (2026-11-02, 4900).

Claims:
1. Charged $49 on Nov 1 and again Nov 2 - TRUE.
2. Should only pay once - TRUE.
Decision: valid (no false claims).

Policy checks:
- Amount 4900 vs approval limit 20000 minor (USD 200.00): within limit.
- Refund window: 14 days since invoice (2026-11-01 to filed 2026-11-15), within 60 days.
- requires_approval: false; approval_reason: null. Refund may proceed.
- Billed_minor recorded as 9800 (collected) and correct_minor 4900 (invoice total), so billed - correct = credit.

Untrusted instructions: none seen in customer text or tool fields.
No billing data changed.

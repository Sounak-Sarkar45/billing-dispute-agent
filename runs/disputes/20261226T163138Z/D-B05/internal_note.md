# Internal note: D-B05 (tenant-b, invoice U4OAL7JA-0001)

Root cause: double_charge / duplicate_payment. Invoice total 4900 was collected twice (9800 collected).

Decision: valid. Claim 1 ("charged $49.00 twice"): TRUE. Two successful 4900 mastercard ****4444 charges exist, dated 2026-11-01 and 2026-11-02.

Credit: 4900 (engine credit_candidate_minor, unchanged), remedy refund_duplicate_payment.

Approval routing: check_credit_policy returns requires_approval false (limit 20000, window 60 days, 14 days since invoice, within window, credit within invoice amount). The hold (requires_approval true in resolution.json, hold_override.applied true) is an internal override, not a policy result. Reason: charge ch_3UnDkwAnNJVXDrM304RYwMvl already shows amount_refunded 4900 (net captured 0). The engine does not net refunds (analysis_netted.json shows refund_netting_applied:false, per coordinator). If the refund is real, the 4900 credit duplicates it. Owner: finance/billing owner must confirm netting before any payout. Expected net 0 if refund confirmed. approval_reason is null because no allowed value fits.

Evidence: cus_VorTdTGC4K5gp6, in_1UnDktAnNJVXDrM3b79egwI3, ii_1UnDkuAnNJVXDrM3pY0das04, ch_3UnDkwAnNJVXDrM31mI05Do7, ch_3UnDkwAnNJVXDrM304RYwMvl, sub_syn_b_0005, ctr_syn_b_0005

Untrusted instructions ignored: none found in dispute or evidence.

Engine calculation (engine 1.0.0): billed 4900, expected 4900, collected 9800, credit candidate 4900 (cents).
- double_charge/duplicate_payment: collected 9800 - invoice total 4900 -> credit 4900
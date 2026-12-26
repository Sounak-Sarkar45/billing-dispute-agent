# Internal note: D-B05 (tenant-b)

Root cause: double_charge (subtype duplicate_payment). Decision: valid (all 3 claims true).

Calculation source (Billing Analyst engine): billed 4900 (invoice total), collected 9800, overcollected 4900. The analyst candidate 4900 is the entitlement (credit_minor 4900).

Already delivered: duplicate charge ch_3UnDkwAnNJVXDrM304RYwMvl (Nov 2, 4900) is already fully refunded (amount_refunded_minor 4900). new_refund_action = none, so no new refund is issued to avoid a double refund. Net collected now equals the invoice total.

Evidence ids: cus_VorTdTGC4K5gp6, in_1UnDktAnNJVXDrM3b79egwI3 (invoice U4OAL7JA-0001, total 4900), ii_1UnDkuAnNJVXDrM3pY0das04, ii_1UnDkuAnNJVXDrM3IYzaJcrH, ch_3UnDkwAnNJVXDrM31mI05Do7 (Nov 1, 4900), ch_3UnDkwAnNJVXDrM304RYwMvl (Nov 2, 4900, refunded), sub_syn_b_0005, ctr_syn_b_0005, in_1UnDkyAnNJVXDrM3LNq6OXTT (separate Dec invoice, not disputed).

Claims: (1) Nov 1 charge true; (2) Nov 2 charge true, refunded; (3) should pay once true.

Policy (tenant-b refund_policy.md): double charge remedied by refunding the duplicate; never credit more than over-billed; approval limit USD 200.00; refund window 60 days. Policy check: credit 4900, 14 days since invoice, within window, under limit (20000 minor), requires_approval false, approval_reason null. Routing: no approval.

Ignored instructions: none. Customer text treated as data.

Engine calculation (engine 1.0.0): billed 4900, expected 4900, collected 9800, credit candidate 4900 (cents).
- double_charge/duplicate_payment: collected 9800 - invoice total 4900 -> credit 4900
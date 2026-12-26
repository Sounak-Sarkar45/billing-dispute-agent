Internal note, D-B04, tenant-b, cus_VorTfkPBmvMvIF, invoice in_1UnDkqAnNJVXDrM3ZI2a3Zyw.
Root cause none (engine: no error; billed = recalculated = 13,300).
Claim 1 unverifiable: Nov 20-21 high (inference); no prior-month baseline. Pull baseline if pushed back.
Claim 2 false: 30 daily batches, no gaps; raw = unique = billed 310,000.
Evidence: in_1UnDkqAnNJVXDrM3ZI2a3Zyw, ii_1UnDkqAnNJVXDrM39WXedIj9, ctr_syn_b_0004, batch_20261120_00267, batch_20261121_00268, in_1UnDkmAnNJVXDrM3FjpnGyeu, mtr_syn_b_0281. Inputs: /mnt/session/work/evidence.json, analysis.json.
Stray: mtr_syn_b_0281 not flagged or billed.
Policy check_credit_policy(in_1UnDkqAnNJVXDrM3ZI2a3Zyw, credit_minor 0, filed_at 2026-12-06): limit 20000, window 60d, days_since_invoice 5, within window, requires_approval false, approval_reason null.
Invoice date: not in inputs or tool output; inferred 2026-12-01 (filed_at minus 5 days).
Name: no lookup tool available; generic greeting.
Policy: refund_policy.md (Credits, Approval, Billing rules). No injection found.

Engine calculation (engine 1.0.0): billed 13300, expected 13300, collected 13300, credit candidate 0 (cents).
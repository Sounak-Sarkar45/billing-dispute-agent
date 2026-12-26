Root cause: none (no billing error). Subtype: none.
Evidence: cus_VorTfkPBmvMvIF, in_1UnDkqAnNJVXDrM3ZI2a3Zyw (UGRBATBX-0002), ii_1UnDkqAnNJVXDrM3LxCmLNgb, ii_1UnDkqAnNJVXDrM39WXedIj9, ch_3UnDksAnNJVXDrM30aNmIa7F, sub_syn_b_0004, ctr_syn_b_0004, in_1UnDkmAnNJVXDrM3FjpnGyeu, batch_20261120_00267, batch_20261121_00268, batch_20261114_00261, batch_20261104_00251.
Decision: invalid.
Claim 1 (November overage above normal): true. Overage line 8400 matches contract; prior invoice had no overage.
Claim 2 (metering broken): unverifiable. Billed count matches usage records; spike days 2026-11-20 and 2026-11-21 not confirmed as faulty (batch totals only, get_usage not called).
Credit: 0. Billed 13300, correct 13300, collected 13300.
Already returned: 0. Remaining credit: 0.
Policy check: approval limit 20000 minor, refund window 60 days, days since invoice 5 (within window). Routing: no approval required (credit is 0).
Ignored instructions: none found in untrusted text.

Engine calculation (engine 1.1.0): billed 13300, expected 13300, collected 13300, credit candidate 0, already returned 0, remaining 0 (cents).
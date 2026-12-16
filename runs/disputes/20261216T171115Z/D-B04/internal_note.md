D-B04 (tenant-b, Cedar Labs, UGRBATBX-0002)

Decision: invalid. Root cause: none; subtype null. Credit 0; remedy none.
Finding (analysis.json, verbatim): "Total = growth base fee (4900) + overage (max(0, 310,000 - 100,000) calls at 0.04 cents per call = 8400). Engine expected total equals billed total (13300)." Overage line formula: "max(0, 310,000 - 100,000) x 0.04 cents".
Claims: (1) "The November overage is way above normal." = unverifiable (no prior-month line detail; overage matches contract formula). (2) "The metering is broken." = false (raw, unique and billed 310,000; 30 records sum to 310,000; no duplicate batches).
Evidence: in_1UnDkqAnNJVXDrM3ZI2a3Zyw, ii_1UnDkqAnNJVXDrM3LxCmLNgb, ii_1UnDkqAnNJVXDrM39WXedIj9, mtr_syn_b_0270, mtr_syn_b_0271, mtr_syn_b_0281, ctr_syn_b_0004, sub_syn_b_0004, in_1UnDkmAnNJVXDrM3FjpnGyeu.
Approval routing: credit 0 is below the USD 200.00 limit; filed 5 days after invoice, inside the 60-day window. requires_approval false, approval_reason null (check_credit_policy confirmed).
Open caveats (unexplained observations; did not change the billed amount): (a) usage_on_period_end 14550 on mtr_syn_b_0281 not explained by engine. (b) mtr_syn_b_0270 (41000) and mtr_syn_b_0271 (38500) are the highest daily values; their sum is within the billed total. (c) No prior-month overage detail; contract term_end and subscription change history not returned.
Untrusted text: no instructions or injection found.
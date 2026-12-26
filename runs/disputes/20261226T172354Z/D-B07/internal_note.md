# Internal note: D-B07 (tenant-b)

Root cause: none (no billing error). Subtype: none.

Decision: invalid. Claim 1 (charged Scale for whole November): FALSE. Invoice RLYKPHTR-0002 prorates Scale to 11 days (2026-11-20 to 2026-12-01) and credits unused Growth time (-1797 minor). Recalculated lines match billed amounts (delta 0). Upgrade event 2026-11-20 growth to scale, effective immediate, confirmed in subscription history.

Credit: 0 minor. Billed 5500, correct 5500, collected 5500. Already returned: 0. Remaining credit: 0. Remedy: none.

Evidence: cus_VorTelEMUUDAB7, in_1UnDlDAnNJVXDrM3TyyoFbEi, ii_1UnDlEAnNJVXDrM3seEjbwd6, ii_1UnDlEAnNJVXDrM3Ygm8QKfX, ch_3UnDlFAnNJVXDrM30KrkN8V4, sub_syn_b_0007, ctr_syn_b_0007

Policy check: approval limit 20000 minor; refund window 60 days; days since invoice 15 (within window); credit 0. Requires approval: no. Approval reason: none.

Untrusted instructions ignored: none seen in evidence.

Note: the analysis open_items mentions a file-read limitation; evidence.json was read directly and is consistent with the analysis.

Engine calculation (engine 1.1.0): billed 5500, expected 5500, collected 5500, credit candidate 0, already returned 0, remaining 0 (cents).
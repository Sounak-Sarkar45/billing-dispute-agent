# Internal note: D-B07 (tenant-b, cus_VorTelEMUUDAB7, invoice RLYKPHTR-0002)

Root cause: none (subtype null). Analysis: billing_error_found=false, findings=[], credit_candidate_minor=0, billed=expected=collected=5500.

Proration formula (verbatim from analysis.json engine_steps):
- ii_1UnDlEAnNJVXDrM3seEjbwd6: '-4900 x 11/30 days (unused growth)' = -1797
- ii_1UnDlEAnNJVXDrM3Ygm8QKfX: '19900 x 11/30 days (remaining scale)' = 7297
- Net 5500 = collected. Line deltas 0, tax 0.

Growth offset: Nov 1 invoice RLYKPHTR-0001 (in_1UnDl9AnNJVXDrM3jw10tqse) billed Growth 4900 for Nov 1 to Dec 1, no Scale line. Disputed invoice credits 1797 Growth for Nov 20 to Dec 1. No double counting.

Evidence: in_1UnDlDAnNJVXDrM3TyyoFbEi, ii_1UnDlEAnNJVXDrM3seEjbwd6, ii_1UnDlEAnNJVXDrM3Ygm8QKfX, in_1UnDl9AnNJVXDrM3jw10tqse, ii_1UnDlAAnNJVXDrM3u4GHqSon, ch_3UnDlFAnNJVXDrM30KrkN8V4, sub_syn_b_0007, ctr_syn_b_0007.

Claims:
1. Upgrade on Nov 20: TRUE.
2. Scale charged all of November: FALSE (Scale line starts Nov 20).

Decision: invalid. Remedy none. Credit 0.
Policy (refund_policy.md, Approval): credit under limit; filed 15 days after invoice (60-day window). check_credit_policy: requires_approval=false, approval_reason=null, route null.

Unverified: Nov 1 payment not looked up; Dec 1 invoice RLYKPHTR-0003 not fetched; engine gave date only, no time. Not material, as the invoice reconciles.

Untrusted text: customer subject and message contain no instructions. None ignored.
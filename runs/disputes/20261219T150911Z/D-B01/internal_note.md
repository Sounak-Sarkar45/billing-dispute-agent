# Internal note: D-B01 (tenant-b)

Customer: Lumen Robotics (cus_VorToWOJXpZB7H). Invoice JMRCNCVA-0002 (in_1UnDkTAnNJVXDrM34WgruoCD), dated 2026-12-01, filed 2026-12-03.

Decision: valid. Root cause: metering_bug, subtype duplicate_ingestion. Remedy: credit_note, USD 3.60 (360 minor).

Formula (verbatim from analysis.json): "max(0, 180,000 - 100,000) x 0.04 cents = 3200; billed max(0, 189,000 - 100,000) x 0.04 cents = 3560; delta 360"
Billed 8460, correct 8100 (minor). Batch batch_20261114_00045 ingested twice on 2026-11-15 (00:15 and 00:47 UTC), mtr_syn_b_0046 duplicate of mtr_syn_b_0045.

Evidence: in_1UnDkTAnNJVXDrM34WgruoCD, ii_1UnDkTAnNJVXDrM34nZGSbDy, mtr_syn_b_0045, mtr_syn_b_0046, batch_20261114_00045.

Claims:
- Customer logs show about 180,000 calls: unverifiable (logs not accessible; platform unique count is 180,000).
- Billed for 189,000 calls: true.
- Request to check usage: not a claim, not scored.

Policy checks: credit 360 vs approval limit 20000 minor (not above). Days since invoice 2, within 60-day window. requires_approval = false.

Open items: get_subscription returned no plan-change history (not verified as complete). Usage event mtr_syn_b_0063 (5,286 calls, 2026-12-01 UTC) is outside November and not in the billed figure. No billing records were changed.

Untrusted instructions: none seen in the dispute text.

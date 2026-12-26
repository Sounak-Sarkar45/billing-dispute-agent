D-B05 (tenant-b) - Pioneer Works, invoice U4OAL7JA-0001

Root cause: double_charge / duplicate_payment. Invoice total 4900 collected twice (9800 total collected).
Decision: valid. Claim "charged twice on Nov 1 and Nov 2" = TRUE.
Credit: 4900 (refund_duplicate_payment) on the duplicate Nov 2 charge.
Evidence: cus_VorTdTGC4K5gp6, in_1UnDktAnNJVXDrM3b79egwI3, ch_3UnDkwAnNJVXDrM31mI05Do7, ch_3UnDkwAnNJVXDrM304RYwMvl

HOLD: possible existing 4900 refund on the duplicate charge; verify refund record before payout.
Policy check: approval limit 20000 minor; refund window 60 days; 14 days since invoice; within window; credit within invoice amount. Routing: requires_approval=true, set by the hold above (policy check itself returned false; approval_reason left null since no policy reason applies). Credit not cleanly payable until the refund record is verified.

Refund check: evidence shows amount_refunded_minor 4900 on the duplicate Nov 2 charge ch_3UnDkwAnNJVXDrM304RYwMvl. No tool here returns the refund record, so it cannot be confirmed as the same refund. Credit kept at 4900 per the engine rule (credit_minor must equal analysis candidate). If the reviewer confirms the existing refund is this dispute's refund, do not pay 4900 again.
Flag for reviewer: Nov 2 charge ch_3UnDkwAnNJVXDrM304RYwMvl already shows amount_refunded_minor 4900 in the payment record. Confirm before executing so the 4900 is not refunded twice. Credit amount left as analysis value per policy.

Untrusted instructions ignored: none found in customer dispute or evidence.

Engine calculation (engine 1.0.0): billed 4900, expected 4900, collected 9800, credit candidate 4900 (cents).
- double_charge/duplicate_payment: collected 9800 - invoice total 4900 -> credit 4900
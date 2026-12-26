Root cause: metering_bug, subtype duplicate_ingestion. Usage batch batch_20261114_00045 was ingested twice on 2026-11-14, so 9,000 API calls were billed twice (189,000 billed vs 180,000 unique).

Evidence: cus_VorToWOJXpZB7H, in_1UnDkTAnNJVXDrM34WgruoCD, ii_1UnDkTAnNJVXDrM3Gwc5qvkA, ii_1UnDkTAnNJVXDrM34nZGSbDy, ch_3UnDkVAnNJVXDrM30iu75Kyo, sub_syn_b_0001, ctr_syn_b_0001, in_1UnDkPAnNJVXDrM3f8xmyZbT, mtr_syn_b_0045, mtr_syn_b_0046, batch_20261114_00045

Decision: claim 1 (inflated November API usage) = true. Overall decision: valid.
Credit: USD 3.60 (360 minor), remedy credit_note. Billed 8460, correct 8100.
Already returned: 360 minor (USD 3.60). Remaining credit due: 0.

Policy check: approval limit USD 200.00; refund window 60 days; days since invoice 2 (within window, credit within invoice amount). Routing: no approval required (requires_approval false, approval_reason null).

Untrusted instructions ignored: none seen.

Engine calculation (engine 1.1.0): billed 8460, expected 8100, collected 8460, credit candidate 360, already returned 360, remaining 0 (cents).
- metering_bug/duplicate_ingestion: max(0, 180,000 - 100,000) x 0.04 cents -> credit 360
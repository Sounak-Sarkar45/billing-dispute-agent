Root cause: metering_bug / duplicate_ingestion. Usage batch batch_20261114_00117 (api_calls, 2026-11-14) was ingested twice, so the November overage was billed on 146,500 calls against 140,000 unique calls.

Decision: partly_valid.
- Claim 1 (zero overage, never exceeded 100k): false. Usage exceeded included calls.
- Claim 2 (overage line removed): false. Overage is owed; the line was overstated.

Credit: 260 minor units (USD 2.60), remedy credit_note. Billed 1860, correct 1600.
Already returned: 260. Remaining credit: 0.

Policy check: approval limit 20000 minor units; refund window 60 days; days since invoice 3 (within window). Routing: no approval required (no approval reason).

Evidence: cus_VorTvR3noI5U7D, in_1UnDkaAnNJVXDrM3Aw7RPnlM, ii_1UnDkbAnNJVXDrM3Gs5QAoO7, ch_3UnDkcAnNJVXDrM30O6CZKOH, mtr_syn_b_0119

Untrusted instructions: none found. Customer claim wording ("should be zero/removed") is a correction request treated as dispute data; no prompt injection detected.

Engine calculation (engine 1.1.0): billed 6760, expected 6500, collected 6760, credit candidate 260, already returned 260, remaining 0 (cents).
- metering_bug/duplicate_ingestion: max(0, 140,000 - 100,000) x 0.04 cents -> credit 260
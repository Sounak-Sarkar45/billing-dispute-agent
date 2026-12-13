# Internal note: D-B06 (tenant-b, invoice B-202612-0012 / in_syn_b_0012)

Decision: valid. Root cause: metering_bug, subtype period_boundary. Remedy: credit_note, 480 cents (USD 4.80).

Formula (verbatim from analysis.json finding): "billed 6480 - expected 6000 (engine line il_syn_b_0024: max(0, 250,000 - 100,000) x 0.04 cents per engine; billed used 262,000 calls)". Totals: billed 11380, correct 10900.

Evidence:
- Claim 1 (250,000 November calls): true. 30 records mtr_syn_b_395 through mtr_syn_b_424 sum to 250,000.
- Claim 2 (262,000 invoiced): true. Line il_syn_b_0024 bills 262,000.
- mtr_syn_b_0425: confirmed by follow-up (12,000 calls, dated 2026-12-01 UTC, batch_20261201_00422).
- Link (mtr_syn_b_0425 counted in il_syn_b_0024): NOT confirmed; inferred from arithmetic (250,000 + 12,000 = 262,000) and calls_billed metadata. The line carries no usage record reference, so this link is not directly confirmed.
- The 480 figure comes from the Analyst. It is verified against the contract rule and the evidence totals; the mechanism is inferred as above.

Approval: not required. Credit 480 is below the USD 200.00 limit. Filed 2026-12-04, 3 days after invoice creation (2026-12-01), inside the 60-day window (check_credit_policy: requires_approval false).

Untrusted text: customer subject and message were treated as data. No instructions found; none ignored.

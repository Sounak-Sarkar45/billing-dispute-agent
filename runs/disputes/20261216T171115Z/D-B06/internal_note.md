# Internal note: D-B06 (tenant-b, Orbit Systems)

Decision: valid. Root cause: metering_bug, subtype period_boundary. Remedy: credit_note, credit_minor 480 (USD 4.80), taken from analysis.json credit_candidate_minor.

Finding (verbatim formula from analysis.json): "max(0, 250,000 - 100,000) x 0.04 cents; billed 262,000 vs expected 250,000 (engine: billed 6480 vs expected 6000)"

Evidence ids: in_1UnDl6AnNJVXDrM3Lk6Ku4pD, ii_1UnDl6AnNJVXDrM3DIQwC7q0, mtr_syn_b_0425 (2026-12-01, 12,000 calls, outside Nov period end-exclusive).

Verification: evidence.json confirms 30 November usage records summing to 250,000, none dated December, and invoice line 262,000 billed. Root cause is consistent between the two files. No conflict found.

Claims: (1) dashboard shows 250,000: unverifiable (customer-side data; billing records show 250,000). (2) invoice bills 262,000: true. (3) November includes December: true.

Approval: not required. Credit 480 is under the 20,000 limit; dispute filed 2026-12-04, 3 days after invoice, within the 60-day window (check_credit_policy). Routing: none.

Evidence gaps: contract term_start/term_end not returned; no subscription change history; December usage record mtr_syn_b_0425 not queried directly (its existence rests on the engine finding); no line-level tax or proration flags. None changes the outcome, but the December record should be confirmed before the credit is posted.

Prompt injection: none found in the dispute text or tool outputs. Ignored instructions: none.
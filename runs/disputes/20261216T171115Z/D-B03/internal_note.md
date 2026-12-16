# Internal note: D-B03 (tenant-b, invoice KQDEBIIM-0002 / in_1UnDkiAnNJVXDrM3Zj64HKDG)

Root cause: metering_bug, subtype duplicate_ingestion. Remedy: credit_note.
Engine formula (verbatim, analysis.json): "max(0, 2,400,000 - 100,000) x 0.04 cents"
Billed 116000, expected 92000, credit 24000 (USD 240.00).

Evidence: in_1UnDkiAnNJVXDrM3Zj64HKDG, ii_1UnDkiAnNJVXDrM36KBhVzzl, mtr_syn_b_0192, mtr_syn_b_0191, ch_3UnDkkAnNJVXDrM31SCcFgJ6, ctr_syn_b_0003.

Claims:
1. Nov 14 batch: TRUE (verified: two 600000 records, same batch, 2026-11-14).
2. 2.4M used / 3M billed: UNVERIFIABLE. Billed 3,000,000 and records total 3,000,000 are verified. The 2.4M unique figure and the duplicate are INFERRED; no tool confirms the duplicate.
3. Correction request: TRUE (overbilled 24000).
Decision: valid (no claim false; unverifiable claim does not downgrade).

Approval: required, reason above_approval_limit (24000 > 20000, USD 200.00 limit).
Refund window: OK (invoice 2026-12-01, filed 2026-12-02).

Anomalies: mtr_syn_b_0209 (51212, dated 2026-12-01) outside billed period, excluded by engine. Subscription has no change history; plan "growth" inferred; term dates null. Invoice tax 0 for CA customer with tax_exempt "none"; not evaluated, may need tax review.

Untrusted instructions ignored: none seen.
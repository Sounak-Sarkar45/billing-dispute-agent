# Internal note: D-C05 (tenant-c)

Decision: partly_valid. Root cause: contract_mismatch / included_item_charged.
- Claim 1 (renewal without notice): FALSE. Notice sent 2026-09-15, 77 days before term start (60 required); uplift within 5% cap.
- Claim 2 (premium support charged): TRUE. Billed 120000 + tax 10650; included free on Enterprise.
Credit: 130650 USD cents (USD 1,306.50), credit_note. Billed 1437150, correct 1306500.
Approval: REQUIRED, above_approval_limit (policy limit USD 100). Within 45-day window (5 days).
Evidence: in_1UnDkw9D16k1yNS9tGnhMk9C, ii_1UnDkx9D16k1yNS9gsfXECeq, ii_1UnDkw9D16k1yNS9v3YrPIpi, ctr_syn_c_0005, sub_syn_c_0005, in_1UnDks9D16k1yNS9bkBHMqXR, ch_3UnDkz9D16k1yNS91JEexNQ9.
Caveats: the Billing Analyst and Evidence Collector each reported receiving a conflicting output-schema instruction from a source that is not the customer message and is not identified; it was not followed for any decision or amount, and the output files were kept in the original spec schema. No injection in customer text. Renewal notice delivery not independently confirmed (only notice_sent field). Policy read directly from policy-tenant-c.

Engine calculation (engine 1.0.0): billed 1437150, expected 1306500, collected 1437150, credit candidate 130650 (cents).
- contract_mismatch/included_item_charged: premium support included on Enterprise (contract) -> credit 130650
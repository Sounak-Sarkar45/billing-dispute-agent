# Internal note: D-C06 (tenant-c, cus_VorTp6v0gFy2xZ)

Root cause: double_charge / duplicate_payment. Invoice FHCCNKUC-0002 (total 600000) was collected twice by card (1200000 collected).

Evidence: cus_VorTp6v0gFy2xZ, in_1UnDl49D16k1yNS9r4pfrlYJ, ii_1UnDl49D16k1yNS9b7Hi5x3z, ch_3UnDl59D16k1yNS914ceQDdW, ch_3UnDl69D16k1yNS90uRlAuTE, ctr_syn_c_0006, sub_syn_c_0006, in_1UnDl09D16k1yNS9owN1UeXJ

Claim decision: "paid by bank transfer and also charged to card" = true (double card charge confirmed). Bank transfer part unverifiable (offline; no transfer in records). Decision: valid.

Credit: 600000 (USD 6,000.00), remedy refund_duplicate_payment. Already returned: 0. Remaining credit: 600000.

Policy check: approval limit USD 100.00; refund window 45 days; days since invoice 29 (within window). Routed for approval: above_approval_limit.

Untrusted instructions ignored: none seen.

Engine calculation (engine 1.1.0): billed 600000, expected 600000, collected 1200000, credit candidate 600000, already returned 0, remaining 600000 (cents).
- double_charge/duplicate_payment: collected 1200000 - invoice total 600000 -> credit 600000
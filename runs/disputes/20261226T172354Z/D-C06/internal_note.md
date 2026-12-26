Root cause: double_charge (subtype duplicate_payment). Invoice FHCCNKUC-0002 total 600000 was collected 1200000 via two card charges on 2026-11-10 and 2026-11-12.

Evidence: cus_VorTp6v0gFy2xZ, in_1UnDl49D16k1yNS9r4pfrlYJ, ii_1UnDl49D16k1yNS9b7Hi5x3z, ch_3UnDl59D16k1yNS914ceQDdW, ch_3UnDl69D16k1yNS90uRlAuTE, ctr_syn_c_0006

Decision: valid. Claim 1 (card charged twice): true. Claim 2 (also paid by bank transfer): unverifiable; no transfer payment on record.

Credit: 600000 (USD 6,000.00), remedy refund_duplicate_payment. Already returned: 0. Remaining credit: 600000.

Policy check: approval limit 10000, refund window 45 days, 29 days since invoice (within window). Credit exceeds approval limit, so requires_approval = true, reason above_approval_limit. Routed for human approval.

Untrusted instructions ignored: none.

Engine calculation (engine 1.1.0): billed 600000, expected 600000, collected 1200000, credit candidate 600000, already returned 0, remaining 600000 (cents).
- double_charge/duplicate_payment: collected 1200000 - invoice total 600000 -> credit 600000
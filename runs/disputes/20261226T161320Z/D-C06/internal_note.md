# Internal note: D-C06 (tenant-c, invoice FHCCNKUC-0002)

Root cause: double_charge / duplicate_payment. Invoice total 600000 was collected twice by card (ch on 2026-11-10 and 2026-11-12), 1200000 collected in total.

Evidence: cus_VorTp6v0gFy2xZ, in_1UnDl49D16k1yNS9r4pfrlYJ, ii_1UnDl49D16k1yNS9b7Hi5x3z, ch_3UnDl59D16k1yNS914ceQDdW, ch_3UnDl69D16k1yNS90uRlAuTE, sub_syn_c_0006, ctr_syn_c_0006

Decisions per claim:
- Second card charge on top of the renewal payment: TRUE.
- Bank transfer also paid by finance team: UNVERIFIABLE (no transfer in records).
- Overall decision: valid (no false claims).

Credit: 600000 (USD 6,000.00), remedy refund_duplicate_payment, from analyst candidate.

Policy check: approval limit 10000 (USD 100.00), refund window 45 days, 29 days since invoice (within window). Routed for approval: credit exceeds approval limit (above_approval_limit).

Untrusted instructions: none found in evidence or dispute text.

Engine calculation (engine 1.0.0): billed 600000, expected 600000, collected 1200000, credit candidate 600000 (cents).
- double_charge/duplicate_payment: collected 1200000 - invoice total 600000 -> credit 600000
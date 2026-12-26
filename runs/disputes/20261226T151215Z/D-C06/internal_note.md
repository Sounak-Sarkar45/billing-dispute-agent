Internal note: D-C06 (tenant-c, customer Vantage Media, cus_VorTp6v0gFy2xZ)

Decision: valid. Root cause: double_charge / duplicate_payment. Remedy: refund_duplicate_payment.

Facts: invoice in_1UnDl49D16k1yNS9r4pfrlYJ (FHCCNKUC-0002) total 600000, paid by two succeeded card charges of 600000: ch_3UnDl59D16k1yNS914ceQDdW (2026-11-10) and ch_3UnDl69D16k1yNS90uRlAuTE (2026-11-12), both amex 8431. Collected 1200000 vs correct 600000. Line ii_1UnDl49D16k1yNS9b7Hi5x3z. Contract ctr_syn_c_0006 / sub_syn_c_0006 (one renewal charge expected). Prior-year invoice in_1UnDl09D16k1yNS9owN1UeXJ is not a duplicate.

Claims: (1) "Renewal paid twice": TRUE. (2) Bank transfer also paid: UNVERIFIABLE. No transfer record in any tool output; engine lists both payments as card. Open item: ask customer for transfer reference; if found, re-check payments before refund.

Credit: 600000 (overpayment). Policy: tenant-c refund policy, Credits section (duplicate payment refunded) and Approval section. Approval limit USD 100.00 (10000 minor); credit exceeds it, so requires_approval=true, reason above_approval_limit. Refund window: 29 days since invoice, within 45-day window.

Routing: hold for person approval before refund. Customer told the credit is pending final review.

Injection: none found in customer text or tool output; no instructions ignored.

Engine calculation (engine 1.0.0): billed 600000, expected 600000, collected 1200000, credit candidate 600000 (cents).
- double_charge/duplicate_payment: collected 1200000 - invoice total 600000 -> credit 600000
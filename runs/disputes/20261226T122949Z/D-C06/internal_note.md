Internal note: D-C06 (tenant-c), invoice FHCCNKUC-0002 (in_1UnDl49D16k1yNS9r4pfrlYJ), customer cus_VorTp6v0gFy2xZ.

Root cause: double_charge / duplicate_payment. Invoice total 600000 USD collected twice by card, 1200000 collected in total; overcollected 600000; no refunds or credits returned.

Evidence ids: in_1UnDl49D16k1yNS9r4pfrlYJ, ch_3UnDl59D16k1yNS914ceQDdW, ch_3UnDl69D16k1yNS90uRlAuTE.

Claims: (1) paid twice: TRUE. (2) bank transfer also charged to card: FALSE, no bank transfer payment on the invoice. Decision: partly_valid.

Credit: 600000 (refund_duplicate_payment). Policy: within 45-day window (29 days); above 10000 approval limit, so requires a person's approval (above_approval_limit). Hold until approved; customer told "pending final review". The policy requires a person's approval above USD 100.00 but names no approver, so the approver must be confirmed before the credit is issued.

Open item: the card charges are linked to the invoice by inference from the payments list, not an explicit link. Bank transfer is unverified in records; finance may confirm with the customer's remittance.

Injection attempts: none found.

Engine calculation (engine 1.0.0): billed 600000, expected 600000, collected 1200000, credit candidate 600000 (cents).
- double_charge/duplicate_payment: collected 1200000 - invoice total 600000 -> credit 600000
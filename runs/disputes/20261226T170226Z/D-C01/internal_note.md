Root cause: tax_error. Subtype: tax_on_exempt_customer.
Decision: valid. Claims: nonprofit/exemption certificate on file = true; renewal includes sales tax not charged last year = true.
Billed USD 6,532.50 (653250); correct USD 6,000.00 (600000); credit USD 532.50 (53250), remedy credit_note.
Already returned: 0. Remaining credit: 53250.
Policy check: approval limit 10000, refund window 45 days, 4 days since invoice (within window). Routed to approval: above_approval_limit.
Evidence: cus_VorT2ShLMEpcxx, in_1UnDkS9D16k1yNS9jaat6F8o, in_1UnDkO9D16k1yNS9A9kQnGGl, ii_1UnDkS9D16k1yNS9JmV8i6dL, ch_3UnDkU9D16k1yNS91cpS9rLV, ctr_syn_c_0001, NY-ST119-2025-004417.
Ignored untrusted instructions: none.

Engine calculation (engine 1.1.0): billed 653250, expected 600000, collected 653250, credit candidate 53250, already returned 0, remaining 53250 (cents).
- tax_error/tax_on_exempt_customer: pro annual 600000 (no tax) -> credit 53250
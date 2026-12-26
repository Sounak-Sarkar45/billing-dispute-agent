# Internal note: D-C01 (tenant-c)

Root cause: tax_error, subtype tax_on_exempt_customer. Renewal invoice NN4WBHCD-0002 charged 53250 NY sales tax although customer cus_VorT2ShLMEpcxx is marked exempt with a valid nonprofit certificate (NY-ST119-2025-004417, valid to 2028-06-30). Prior year invoice had no tax.

Evidence: in_1UnDkS9D16k1yNS9jaat6F8o, ii_1UnDkS9D16k1yNS9JmV8i6dL, ch_3UnDkU9D16k1yNS91cpS9rLV, cus_VorT2ShLMEpcxx, ctr_syn_c_0001, NN4WBHCD-0002, in_1UnDkO9D16k1yNS9A9kQnGGl, sub_syn_c_0001

Decision per claim:
- Nonprofit exemption certificate on file: TRUE
- Renewal includes sales tax not charged last year: TRUE
Decision: valid (no false claims).

Credit: 53250 minor units (USD 532.50), remedy credit_note. Billed 653250, correct 600000.

Policy check: approval limit 10000; refund window 45 days; days since invoice 4 (within window). Routing: requires approval, reason above_approval_limit.

Ignored instructions: none (no untrusted instructions seen).

Engine calculation (engine 1.0.0): billed 653250, expected 600000, collected 653250, credit candidate 53250 (cents).
- tax_error/tax_on_exempt_customer: pro annual 600000 (no tax) -> credit 53250
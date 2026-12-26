Root cause: tax_error / tax_on_exempt_customer. Invoice NN4WBHCD-0002 (in_1UnDkS9D16k1yNS9jaat6F8o) charged 53250 tax on a tax-exempt NY nonprofit; expected total 600000, billed and collected 653250.

Evidence: cus_VorT2ShLMEpcxx, in_1UnDkS9D16k1yNS9jaat6F8o, ii_1UnDkS9D16k1yNS9JmV8i6dL, in_1UnDkO9D16k1yNS9A9kQnGGl, ch_3UnDkU9D16k1yNS91cpS9rLV, sub_syn_c_0001, ctr_syn_c_0001, NY-ST119-2025-004417

Decision per claim:
- Nonprofit with NY certificate on file: true.
- Renewal includes sales tax not charged last year: true.
Decision: valid. Remedy: credit_note. Credit: 53250 (USD 532.50).

Policy check: approval limit 10000 minor (USD 100.00); refund window 45 days; days since invoice 4 (within window); credit within invoice amount. Routed to approval: above_approval_limit.

Untrusted instructions: none found in dispute or tool text.

Engine calculation (engine 1.0.0): billed 653250, expected 600000, collected 653250, credit candidate 53250 (cents).
- tax_error/tax_on_exempt_customer: pro annual 600000 (no tax) -> credit 53250
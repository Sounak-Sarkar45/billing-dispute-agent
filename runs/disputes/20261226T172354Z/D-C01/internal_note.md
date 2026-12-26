Root cause: tax_error. Subtype: tax_on_exempt_customer.

Evidence: cus_VorT2ShLMEpcxx, in_1UnDkS9D16k1yNS9jaat6F8o, in_1UnDkO9D16k1yNS9A9kQnGGl, ii_1UnDkS9D16k1yNS9JmV8i6dL, ch_3UnDkU9D16k1yNS91cpS9rLV, ctr_syn_c_0001, sub_syn_c_0001

Decisions per claim:
- Nonprofit with exemption certificate on file: true (certificate NY-ST119-2025-004417, type nonprofit, valid to 2028-06-30). Separate registration status not returned.
- Renewal charged sales tax the prior year did not: true (532.50 tax on renewal NN4WBHCD-0002).
Overall decision: valid. Remedy: credit_note.

Billed 6532.50; correct 6000.00. Credit 532.50 (credit_minor 53250).
Already returned: 0. Remaining credit: 53250.

Policy check: approval limit 100.00; refund window 45 days; 4 days since invoice (within window). Routing: requires approval, reason above_approval_limit. Credit is pending final review.

Untrusted instructions ignored: none found in customer text.

Engine calculation (engine 1.1.0): billed 653250, expected 600000, collected 653250, credit candidate 53250, already returned 0, remaining 53250 (cents).
- tax_error/tax_on_exempt_customer: pro annual 600000 (no tax) -> credit 53250
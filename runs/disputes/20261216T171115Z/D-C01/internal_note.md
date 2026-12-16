# Internal note: D-C01 (tenant-c, Saffron Logistics, cus_VorT2ShLMEpcxx)

Decision: valid. Root cause: tax_error, subtype tax_on_exempt_customer. Remedy: credit_note.

Finding (analysis.json, verbatim formula): "pro annual 600000 (no tax)". Billed tax 53250 on line ii_1UnDkS9D16k1yNS9JmV8i6dL vs expected 0. Computation: 600000 x 8.875% = 53250 billed; expected 0 (exempt); over-billed 53250. Billed total 653250, expected 600000, paid 653250.

Claims:
1. Nonprofit with NY exemption on file: TRUE (tax_exempt 'exempt'; certificate NY-ST119-2025-004417 valid to 2028-06-30).
2. Renewal includes tax, prior year did not: TRUE (prior invoice in_1UnDkO9D16k1yNS9A9kQnGGl had tax 0).

Approval routing: requires_approval true, reason above_approval_limit (credit 53250 vs limit 10000 minor units). Refund window is not the trigger: filed 2026-12-05, invoice 2026-12-01, 4 days of 45. Customer reply states the credit is pending final review.

Evidence ids: cus_VorT2ShLMEpcxx, in_1UnDkS9D16k1yNS9jaat6F8o, ii_1UnDkS9D16k1yNS9JmV8i6dL, in_1UnDkO9D16k1yNS9A9kQnGGl, ctr_syn_c_0001, ch_3UnDkU9D16k1yNS91cpS9rLV.

Caveats:
- Subscription change history was not returned by get_subscription (sub_syn_c_0001 shows no upgrade/seat/downgrade entries). Not material to the tax finding.
- Certificate document was not returned; only its id in contract terms. Certificate issue date not confirmed.
- Prior-year tax-0 claim is confirmed from invoice in_1UnDkO9D16k1yNS9A9kQnGGl.

Untrusted instructions: none found in the customer claims or tool outputs.

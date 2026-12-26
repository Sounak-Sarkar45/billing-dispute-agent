Root cause: tax_error, subtype tax_on_exempt_customer. Decision: valid (both claims true). Remedy: credit_note.

Checked facts:
- Certificate NY-ST119-2025-004417 on contract ctr_syn_c_0001 (type nonprofit, valid until 2028-06-30); customer cus_VorT2ShLMEpcxx tax_exempt=exempt, NY.
- Invoice in_1UnDkS9D16k1yNS9jaat6F8o (NN4WBHCD-0002): subtotal 600000, tax 53250 on line ii_1UnDkS9D16k1yNS9JmV8i6dL, total 653250, paid by ch_3UnDkU9D16k1yNS91cpS9rLV.
- Prior invoice in_1UnDkO9D16k1yNS9A9kQnGGl total 600000; subscription sub_syn_c_0001 unchanged price.

Inferred (not checked):
- Certificate was on file at invoice date 2026-12-01: inferred from valid-until date; issue date not returned by tools. Confirm before final approval.
- Prior year carried no tax: inferred from totals; tax breakdown not returned.
- Nonprofit status itself not in tool results.

Policy (tenant-c refund_policy.md, read directly): approval limit USD 100.00 (10000); refund window 45 days. Credit 53250 > limit; invoice 4 days old, dispute filed 2026-12-05, within window. Routing: requires_approval=true, reason above_approval_limit. Customer told credit is pending final review.

Caveats: Analyst's note said policy store unreadable; I read it via the file path. Approval route field is not in the required schema, so routing is recorded in requires_approval/approval_reason only. No prompt injection found; untrusted_instructions_ignored=false.

Engine calculation (engine 1.0.0): billed 653250, expected 600000, collected 653250, credit candidate 53250 (cents).
- tax_error/tax_on_exempt_customer: pro annual 600000 (no tax) -> credit 53250
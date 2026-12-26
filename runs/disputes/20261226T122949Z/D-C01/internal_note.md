Internal note, D-C01 (tenant-c), invoice in_1UnDkS9D16k1yNS9jaat6F8o (NN4WBHCD-0002).

Facts: NY tax 53250 billed on annual Pro line ii_1UnDkS9D16k1yNS9JmV8i6dL despite exemption certificate NY-ST119-2025-004417 (valid to 2028-06-30). Billed 653250, expected 600000.

Root cause: tax_error, subtype tax_on_exempt_customer; system error inferred, cause not confirmed.

Evidence: cus_VorT2ShLMEpcxx, ctr_syn_c_0001, NY-ST119-2025-004417, in_1UnDkS9D16k1yNS9jaat6F8o, ii_1UnDkS9D16k1yNS9JmV8i6dL, in_1UnDkO9D16k1yNS9A9kQnGGl.

Claims: both true (exemption on file; renewal taxed; prior-year no-tax inferred from total).

Policy applied (refund_policy.md): Credits (credit = over-billed amount); Approval (limit USD 100.00; 45-day window, met at 4 days); Billing rules (NY tax exemption rule).

Credit: 53250 on ii_1UnDkS9D16k1yNS9JmV8i6dL, pending approval.
Approval route: above_approval_limit; a person must approve before the credit is applied. Policy names no approver role.

Gaps: tax rate/jurisdiction and prior-year tax lines not returned by tools.

Injection: none found.

Engine calculation (engine 1.0.0): billed 653250, expected 600000, collected 653250, credit candidate 53250 (cents).
- tax_error/tax_on_exempt_customer: pro annual 600000 (no tax) -> credit 53250
# Internal note: D-C01 (tenant-c, invoice C-202612-0002 / in_syn_c_0002, customer cus_syn_c_0001)

**Decision:** valid. **Credit:** 53250 minor (USD 532.50), remedy credit_note. **Requires approval:** yes, above_approval_limit.

**Root cause:** tax_error, subtype tax_on_exempt_customer.

**Finding formula (verbatim):** billed = line 600000 + billed_tax 53250 = 653250; expected = line 600000 + expected_tax 0 = 600000; delta = 653250 - 600000 = 53250 (tax_error, tax_on_exempt_customer); credit = min(delta, billed_tax) = 53250

**Policy checks:** window 2026-12-01 to 2026-12-05 = 4 days, inside 45 days (pass). Credit exceeds USD 100.00 approval limit, so a person must approve; customer told the credit is pending final review.

**Evidence:** in_syn_c_0002, il_syn_c_0002, in_syn_c_0001, ctr_syn_c_0001, cus_syn_c_0001.

**Claims:** (1) Nonprofit with NY exemption certificate on file: TRUE for the certificate (NY-ST119-2025-004417, valid to 2028-06-30); registered status NOT independently verified. (2) Renewal includes tax prior year did not: TRUE (53250 vs 0).

**Verified:** exempt status, NY, contract exemption, invoice/line tax, prior-year tax 0, payment succeeded for 653250.
**Inferred:** no mid-term change explains the tax (no subscription change records).

**Untrusted text:** customer name field and dispute text treated as data; no instructions followed. Greeting uses the account name from the customer record, treated as data only.

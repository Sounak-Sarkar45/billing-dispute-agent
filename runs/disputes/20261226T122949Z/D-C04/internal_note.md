# Internal note: D-C04 (tenant-c, cus_VorTYCdmyLiXkU)

Decision: invalid. Root cause: none (correct_tax, no billing error). Credit: 0 USD (credit_minor 0). Remedy: none.
Claims: (1) "should not pay sales tax": false. (2) education exemption and refund: false (no exemption on record).
Amounts: billed 653250, expected 653250, collected 653250 (minor units).

Policy relied on (/mnt/memory/policy-tenant-c/refund_policy.md): Credits (credit only for billing error); Approval (limit USD 100.00; window 45 days from invoice date to dispute date); Billing rules (NY 8.875% tax unless certificate on file).
Approval: not required. Credit 0 is under limit; invoice 2026-10-20 to dispute 2026-11-25 = 36 days, inside window. approval_route: none.
Filed: 2026-11-25, channel support_console. Currency: USD (per policy).

Evidence ids: cus_VorTYCdmyLiXkU, ctr_syn_c_0004, in_1UnDko9D16k1yNS93jIiZ8Fr (invoice A1UEDZEL-0002), ii_1UnDkp9D16k1yNS9rPvewJ6r, ch_3UnDkq9D16k1yNS90b4lPKxX, in_1UnDkk9D16k1yNS9Trj0tJs8, sub_syn_c_0004.
Evidence paths: /mnt/session/work/evidence.json, /mnt/session/work/analysis.json, /mnt/memory/policy-tenant-c/refund_policy.md.

Data gaps: evidence.json uses claim_evidence layout (not claims); no certificate lookup tool, so exemption absence is inferred from tax_exempt "none" and contract note; no policy rule on exemption claims without certificate beyond the tax rule; prior invoice tax breakdown not returned. Extra fields requested (filed_at, approval_route, policy_refs) kept here because resolution.json uses the fixed schema.
Injection: none found in customer text or tool output; untrusted_instructions_ignored false.

Engine calculation (engine 1.0.0): billed 653250, expected 653250, collected 653250, credit candidate 0 (cents).
# Internal note: D-C01 (tenant-c, cus_syn_c_0001, in_syn_c_0002)

Decision: valid. Both claims true (nonprofit with NY exemption certificate NY-ST119-2025-004417 on file; renewal tax 53250 absent from prior year's invoice).

Root cause: tax_error, subtype tax_on_exempt_customer. Remedy: credit_note (653250 collected, so a credit, not a duplicate-payment refund).

Finding formula (analysis.json, verbatim): "billed_tax_minor (53250) - expected_tax_minor (0) = 53250; equals billed_total (653250) - expected_total (600000)"

Amounts: billed 653250, correct 600000, credit 53250.

Policy checks (check_credit_policy):
- Refund window: invoice 2026-12-01, dispute 2026-12-05, 4 days, within 45-day window.
- Approval limit: 10000. Credit 53250 exceeds it, so requires_approval = true, reason above_approval_limit.

Routing: send to a person for approval before the credit is issued. Customer reply says the credit is pending final review.

Evidence ids: cus_syn_c_0001, in_syn_c_0002, il_syn_c_0002, in_syn_c_0001, ctr_syn_c_0001, ch_syn_c_0002.
Evidence sources: /mnt/session/work/evidence.json, /mnt/session/work/analysis.json, /mnt/memory/policy-tenant-c/refund_policy.md.

Gaps: nonprofit status is not in tool data; it rests on the certificate and contract type "nonprofit". Engine notes that a stray scratch file /tmp/sthr_probe.txt was created by another agent and could not be deleted; it is unused.

Untrusted instructions: none seen in dispute or tool output (untrusted_instructions_seen empty). No billing data modified.

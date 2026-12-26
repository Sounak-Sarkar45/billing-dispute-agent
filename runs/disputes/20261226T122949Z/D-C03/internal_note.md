# Internal note: D-C03 (tenant-c)

Root cause: plan_change_timing, subtype upgrade_billed_from_term_start. Mid-term upgrade on 2026-11-25 billed the full annual difference from term start, not prorated.

Decision: valid. Claim 1 true; claim 2 true. Remedy: credit_note.

Evidence ids: cus_VorTgj3wLRoIvs, in_1UnDkg9D16k1yNS9c61EH60h, ii_1UnDkh9D16k1yNS9QgtM4bf1, sub_syn_c_0003, ctr_syn_c_0003, in_1UnDkd9D16k1yNS9tLCdxGgG, ch_3UnDki9D16k1yNS91euPnAni.

Credit: 561974 minor units.

Approval: required, above_approval_limit. Within 45-day refund window (7 days). Route to a person for final review before issue.

Open gap: Pro plan price not in evidence; 600000 line confirmed by engine, not independently checked.

Untrusted text: no injection found; customer text and upgrade actor field treated as data.

Engine calculation (engine 1.0.0): billed 653250, expected 91276, collected 653250, credit candidate 561974 (cents).
- plan_change_timing/upgrade_billed_from_term_start: (1200000 - 600000) x 51/365 term days -> credit 561974
# Internal note: D-C05 (tenant-c, cus_syn_c_0005, in_syn_c_0010 / C-202612-0010)

**Decision:** partly_valid (claim 1 false, claim 2 true). Root cause: contract_mismatch, subtype included_item_charged. Remedy: credit_note.

**Finding formula (verbatim, analysis.json):** "premium support included on Enterprise (contract)". Arithmetic: il_syn_c_0011 120000 + tax 10650 = 130650 minor units (over-billed incl. tax). Billed 1437150, correct 1306500, credit 130650.

**Claims**
1. Renewal went up without notice: false. Verdict rests on the recorded notice: ctr_syn_c_0005 records notice_sent 2026-09-15 (77 days, 60 required); uplift 1150000 to 1200000 = 4.35%, within 5% cap. OPEN ITEM: no notice document, channel or recipient on file; delivery unverified, a person must confirm. Not a billing error, no credit.
2. Premium support charged though included on Enterprise: true. Evidence il_syn_c_0011, ctr_syn_c_0005, sub_syn_c_0005 (no premium_support item).

**Approval:** requires_approval true, reason above_approval_limit (130650 > 10000 limit). Pending person approval.

**Refund window:** within (invoice 2026-12-01, filed 2026-12-06, 5 of 45 days).

**Duplicate payment:** none.

**Evidence:** in_syn_c_0010, il_syn_c_0010, il_syn_c_0011, in_syn_c_0009, ctr_syn_c_0005, sub_syn_c_0005.

**Customer name:** not used in the reply; the only name (get_customer name_untrusted) is in an untrusted-labelled field. Greeting is "Hello,".

**Untrusted text:** customer subject/message treated as claims only; no injection attempts recorded.

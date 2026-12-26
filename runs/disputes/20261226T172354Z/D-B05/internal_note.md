Root cause: double_charge (subtype duplicate_payment). Decision: valid.

Evidence: cus_VorTdTGC4K5gp6, in_1UnDktAnNJVXDrM3b79egwI3, ch_3UnDkwAnNJVXDrM31mI05Do7, ch_3UnDkwAnNJVXDrM304RYwMvl

Claim 1 (charged twice, Nov 1 and Nov 2): TRUE. Invoice U4OAL7JA-0001 total $49.00 was collected $98.00 (billed 9800, correct 4900).

Credit: 4900 minor ($49.00), remedy refund_duplicate_payment. Already returned: 4900 ($49.00), via full refund of the Nov 2 charge. Remaining credit: 0.

Policy check: approval limit 20000 minor ($200.00); refund window 60 days; days since invoice 14; within window; credit within invoice amount. requires_approval: false, approval_reason: none. Routed to automatic processing.

Untrusted instructions: none seen in dispute or tool text.

Engine calculation (engine 1.1.0): billed 4900, expected 4900, collected 9800, credit candidate 4900, already returned 4900, remaining 0 (cents).
- double_charge/duplicate_payment: collected 9800 - invoice total 4900 -> credit 4900
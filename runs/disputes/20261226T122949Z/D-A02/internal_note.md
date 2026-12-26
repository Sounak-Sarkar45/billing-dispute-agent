# Internal note: D-A02 (tenant-a, cus_VorQgko4yDcUxK)

Root cause: double_charge, subtype duplicate_payment. Invoice in_1UnDiG5K9DW5RX2oofzYQtbm total 9600; collected 19200 (billed_minor 19200, correct_minor 9600). Line recalculation delta 0, so no plan, seat or tax error.

Evidence ids: in_1UnDiG5K9DW5RX2oofzYQtbm; ch_3UnDiI5K9DW5RX2o00O4C6o9 (9600, succeeded, 2026-11-01); ch_3UnDiJ5K9DW5RX2o0X1w3Zlq (9600, succeeded, 2026-11-01, duplicate); sub_syn_a_0002.

Claims: (1) double charge: true; (2) each charge 9600: true; (3) one subscription: true.
Decision valid. Remedy: refund_duplicate_payment of 9600. Credit not issued; decision only.

Policy: Credits section (double charge = refund of duplicate payment; credit = over-billed amount). Approval section: approval limit USD 50.00 (5000 minor); a credit above it needs a person's approval. 9600 > 5000, so requires_approval=true, reason above_approval_limit. Refund window (30 days from invoice date): 19 days, inside window, not a routing reason. The policy states the threshold clearly.

Routing: pending human approval. The policy does not name the approver; confirm who approves. Field approval_policy_section is extra to keep approval_reason in its allowed enum.

Open: confirm refund target ch_3UnDiJ5K9DW5RX2o0X1w3Zlq; evidence shows one subscription object, not full history. No prompt injection found in dispute text or tool outputs.

Engine calculation (engine 1.0.0): billed 9600, expected 9600, collected 19200, credit candidate 9600 (cents).
- double_charge/duplicate_payment: collected 19200 - invoice total 9600 -> credit 9600
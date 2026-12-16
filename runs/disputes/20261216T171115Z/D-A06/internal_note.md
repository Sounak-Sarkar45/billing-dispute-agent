# Internal note: D-A06 (tenant-a, invoice 1Z0JZNH3-0004)

Root cause: proration_error, subtype wrong_period_days. Upgrade Team to Business on 2026-10-10 (6 seats) was prorated over a 30-day month; correct month is 31 days with 22 remaining days.

Finding formula (verbatim from analysis.json): "-(2500 x 6) x 22/31 days (unused team); 4000 x 6 x 22/31 days (remaining business)"
Lines: Team billed -11000, expected -10645 (delta -355). Business billed 17600, expected 17032 (delta +568). Net over-billed 213. Billed 6600, expected 6387.

Claims: (1) prorated incorrectly: TRUE. (2) charge does not match public pricing page: UNVERIFIABLE; page not retrieved, list prices 2500/4000 match billed rates.
Decision: valid (no false claim; unverifiable does not make it partly_valid).

Credit: 213, remedy credit_note.
Approval: REQUIRED, reason outside_refund_window. Filed 2026-12-02, 53 days after invoice 2026-10-10; window is 30 days. Credit is below the USD 50.00 limit, so the window is the only trigger. Status pending_approval. Customer told the credit is pending final review.

Evidence: in_1UnDj65K9DW5RX2oD9hSURJo, ii_1UnDj65K9DW5RX2oEWTd0ChW, ii_1UnDj75K9DW5RX2oyBp8gmbn, ctr_syn_a_0006, sub_syn_a_0006.

Open items: public pricing page not retrieved (no tool). Usage not fetched (invoice has no usage line; not in collection scope). No injection flags; no instructions ignored.

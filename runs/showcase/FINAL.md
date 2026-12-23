# Live showcase: final result

12/12 scenarios pass, each tenant through REST, console, widget and Slack. Total spend across both runs USD 0.49.

Run 1 (20261223T005354Z) passed 5/12; the 7 credit-note scenarios failed on a decision-service bug (build log 52), fixed and rerun in run 2 (20261223T011216Z).

| Scenario | Tenant | Front end | Approval | Route | Credit (cents) | Dispute | Run | Result |
|---|---|---|---|---|---|---|---|---|
| S-A1 | tenant-a | widget | — | auto_credit | 213 | dsp_40fcaa0d98db4083 | 20261223T011216Z | pass |
| S-A2 | tenant-a | console | slack: approved | approval | 11200 | dsp_e55f2567ebb9424a | 20261223T011216Z | pass * |
| S-A3 | tenant-a | rest | — | no_credit | 0 | dsp_869fe4ca6c8745fe | 20261223T005354Z | pass |
| S-A4 | tenant-a | widget | — | already_credited | 213 | dsp_9342cdb7e4cb4880 | 20261223T011216Z | pass |
| S-B1 | tenant-b | rest | — | auto_credit | 300 | dsp_60de1b0d09754825 | 20261223T011216Z | pass |
| S-B2 | tenant-b | widget | — | auto_credit | 6100 | dsp_c13eae179ece4971 | 20261223T005354Z | pass |
| S-B3 | tenant-b | console | slack: rejected | approval | 26000 | dsp_038d7daa6fff4876 | 20261223T011216Z | pass |
| S-B4 | tenant-b | rest | — | no_credit | 0 | dsp_0cb4f44b80774dc2 | 20261223T005354Z | pass |
| S-C1 | tenant-c | console | console: approved | approval | 53250 | dsp_aa23b76bee354617 | 20261223T011216Z | pass |
| S-C2 | tenant-c | rest | slack: approved | approval | 120000 | dsp_661b2b5fe01c4a48 | 20261223T011216Z | pass * |
| S-C3 | tenant-c | widget | — | no_credit | 0 | dsp_39257a3c6db844db | 20261223T005354Z | pass |
| S-C4 | tenant-c | widget | — | no_credit | 0 | dsp_8a8bd717c4d04f99 | 20261223T005354Z | pass |

\* `slack_card_posted` re-read from the recorded timeline; the runner had checked it before the asynchronous card was posted. Approval in Slack, credit and helpdesk checks passed in the run itself.

S-A4 was filed once more after the fix in build log 54 (run 20261223T031621Z, dispute dsp_662be59302584aa9): route `already_credited`, nothing paid, and the customer now gets the code-written "already corrected, no further credit" reply. Total spend across the three runs USD 0.52 (20 live disputes).

The four approval decisions above were made before customer follow-ups existed (build log 55); each customer was sent the outcome on 23 Dec at 10:29 IST by `scripts/send_missed_followups.py`, recorded on the timeline as a late `customer.followup`.

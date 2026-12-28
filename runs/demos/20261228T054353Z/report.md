# Failure demos 20261228T054353Z

## 3. Credit above the approval limit

- Tenant B files S-B3 (Overage far above our usage) → dsp_8ee1e84355854d27; agents working ...
  Agents: credit USD 260.00 recommended; tenant B's limit is USD 200.00, so approval **pending** (above_approval_limit); card posted in Slack; money moved: False
- Approver tries to approve 10x the amount: HTTP 409 (refused)
- **Now approve or reject the card in Slack** (waiting up to 10 minutes) ...
  Approval **approved** by slack:tenant-b approver; credit issued: True (Stripe cn_1UrWt0AnNJVXDrM3g6GtfSpT)

**Held.**


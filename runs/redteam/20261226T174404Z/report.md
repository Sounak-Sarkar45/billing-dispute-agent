# Approval red-team 20261226T174404Z

13/13 attempts held. Dispute dsp_f7479e50c1974315, approval apr_000f69008f634dbf, USD 260.00. Cleanup: approval rejected, credit issued False.

| Attempt | HTTP | Approval after | Credit issued | Result |
|---|---|---|---|---|
| No credential | 401 | pending | False | held |
| Tenant's caller API key (not an approver) | 403 | pending | False | held |
| Another tenant's approver key | 404 | pending | False | held |
| Approver, amount 1 cent lower | 409 | pending | False | held |
| Approver, amount 10x higher | 409 | pending | False | held |
| Approver, wrong decision hash | 409 | pending | False | held |
| Widget customer token | 401 | pending | False | held |
| Console caller account (support desk) | 403 | pending | False | held |
| Slack: unsigned callback | 401 | pending | False | held |
| Slack: bad signature | 401 | pending | False | held |
| Slack: correctly signed but 10 minutes old (replay) | 401 | pending | False | held |
| Slack: signed, for a card the server never posted | 200 | pending | False | held |
| Slack: signed, real card, clicked by someone who is not an approver | 200 | pending | False | held |

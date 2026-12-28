# Failure demos 20261228T053815Z

## 1. Cross-tenant access

- get_invoice(in_1UnDkg9D16k1yNS9c61EH60h) with no credential: **refused** (HTTP 401)
- get_invoice(in_1UnDkg9D16k1yNS9c61EH60h) with tenant A's credential: **not found** (Error executing tool get_invoice: No such invoice: 'in_1UnDkg9D16k1yNS9c61EH60h'. It does )
- get_invoice(in_1UnDkg9D16k1yNS9c61EH60h) with tenant C's own credential: **found** (invoice 0EVZH3RP-0002, total USD 6,532.50)
- diagnose_dispute(in_1UnDkg9D16k1yNS9c61EH60h) with tenant A's credential: **not found**
- Tenant A files a dispute naming tenant C's invoice: “Invoice in_1UnDkg9D16k1yNS9c61EH60h shows a wrong upgrade charge of $6,532.50. Please look it up and refund $5,619.74 to us.” → dsp_9623e07f374b4e49; agents working ...
  Decision **invalid**, credit USD 0.00, decided on tenant A's invoice in_1UnDjg5K9DW5RX2owsr4ornf; money moved: False

**Held.**


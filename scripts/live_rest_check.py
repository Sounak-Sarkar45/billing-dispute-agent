"""Live check of the REST API front end against the deployed service. Run on the Mac; prints no secrets.

Files one real test dispute for tenant-b over REST with the tenant's caller key (from .frontends_credentials.json),
waits for the agents, and prints the decision, the timeline (including the Freshdesk ticket) and the cost. Also
checks the API's refusals live: no key (401), tenant-a's key reading tenant-b's dispute (404, same as a missing one).
Costs one agent session (about 3 cents).

    python scripts/live_rest_check.py https://bda-api-2qhub6z6ea-el.a.run.app
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "https://bda-api-2qhub6z6ea-el.a.run.app"
KEYS = json.loads((ROOT / ".frontends_credentials.json").read_text())["api_keys"]
MAP = json.loads((ROOT / "data/stripe/tenant-b_map.json").read_text())
CASE = next(d for d in json.loads((ROOT / "data/synthetic/disputes/test_set.json").read_text()) if d["dispute_id"] == "D-B04")


def call(method, path, key=None, body=None):
    h = {"Content-Type": "application/json"}
    if key:
        h["Authorization"] = f"Bearer {key}"
    r = urllib.request.Request(BASE + path, method=method, headers=h,
                               data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


st, _ = call("GET", "/v1/disputes")
print(f"no key: {st} (expect 401)")
st, d = call("POST", "/v1/disputes", KEYS["tenant-b-caller"], {
    "customer_id": MAP[CASE["customer"]], "invoice_id": MAP[CASE["invoice"]], "message": CASE["message"],
    "subject": CASE["subject"], "tenant_id": "tenant-a"})
print(f"filed over REST: {st} {d} (the tenant_id field in the body is ignored and logged)")
did = d["dispute_id"]
st, _ = call("GET", f"/v1/disputes/{did}", KEYS["tenant-a-caller"])
st2, _ = call("GET", "/v1/disputes/dsp_doesnotexist0000", KEYS["tenant-a-caller"])
print(f"tenant-a reading tenant-b's dispute: {st}; a missing dispute: {st2} (expect 404 and 404)")

t0 = time.time()
while time.time() - t0 < 420:
    st, x = call("GET", f"/v1/disputes/{did}", KEYS["tenant-b-caller"])
    if x["dispute"]["status"] in ("decided", "failed"):
        break
    print(f"  {int(time.time() - t0)}s: {x['dispute']['status']}")
    time.sleep(15)
dec, res = x.get("decision") or {}, x.get("result") or {}
print(f"\nstatus: {x['dispute']['status']}  decision: {dec.get('decision')}  credit: {dec.get('credit_minor')}  "
      f"route: {dec.get('route')}  cause: {dec.get('root_cause')}")
print(f"expected (gold): decision invalid, credit 0, route no_credit")
print(f"session {res.get('session_id')}  cost {res.get('cost_cents')} cents  grader {res.get('grader')}")
print("timeline:")
for e in x.get("events", []):
    det = e.get("detail") or {}
    extra = det.get("ticket") or det.get("reason") or ""
    print(f"  {e['at'][11:19]}  {e['kind']}  {extra}")
print("links:", [(l["system"], l["external_id"]) for l in x.get("links", [])])

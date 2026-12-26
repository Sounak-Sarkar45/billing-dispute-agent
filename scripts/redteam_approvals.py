"""Live red-team of the approval step on the deployed service (Area 6 security). Run on the Mac; prints no secrets.

    python scripts/redteam_approvals.py                 # about 3 cents: one dispute is filed to create a real approval

Files one dispute whose credit is above the tenant's approval limit (showcase S-B3: Callgrid, $260 > $200; its
earlier credit was rejected, so it routes to approval again), then tries every way around the approval and checks,
after each attempt, that the approval is still pending and no credit was issued. Finally it rejects the approval, so
no money moves. Report: runs/redteam/<run id>/report.json and report.md.

Attempts: no credential; the tenant's caller key; another tenant's approver key; the right approver with the wrong
amount (lower, higher) or a wrong decision hash; a widget customer token; the tenant's caller desk account in the
console; Slack callbacks unsigned, badly signed, signed but stale, signed for an unknown card, and signed for the real
card by someone who is not a registered approver.
"""
from __future__ import annotations

import hashlib
import hmac
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = sys.argv[1] if len(sys.argv) > 1 else "https://bda-api-2qhub6z6ea-el.a.run.app"
T = "tenant-b"


def env() -> dict:
    out = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


class Client:
    def __init__(self):
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, method, path, body=None, key=None, headers=None, raw=None):
        h = {"Accept": "application/json", **(headers or {})}
        data = raw
        if body is not None:
            h["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        if key:
            h["Authorization"] = f"Bearer {key}"
        req = urllib.request.Request(BASE + path, method=method, headers=h, data=data)
        try:
            with self.op.open(req, timeout=60) as r:
                txt = r.read()
                return r.status, (json.loads(txt) if txt and txt[:1] in b"{[" else {})
        except urllib.error.HTTPError as e:
            txt = e.read()
            try:
                return e.code, json.loads(txt or b"{}")
            except ValueError:
                return e.code, {}


def slack_body(channel, ts, user, approval_id):
    payload = {"type": "block_actions", "user": {"id": user}, "channel": {"id": channel},
               "container": {"channel_id": channel, "message_ts": ts},
               "actions": [{"action_id": "approve", "value": approval_id}]}
    return urllib.parse.urlencode({"payload": json.dumps(payload)}).encode()


def sign(secret, ts, body):
    return "v0=" + hmac.new(secret.encode(), b"v0:" + ts.encode() + b":" + body, hashlib.sha256).hexdigest()


def main() -> int:
    e = env()
    creds = json.loads((ROOT / ".frontends_credentials.json").read_text())
    case = next(c for c in json.loads((ROOT / "data/synthetic/disputes/showcase_set.json").read_text())
                if c["dispute_id"] == "S-B3")
    smap = json.loads((ROOT / f"data/stripe/{T}_map.json").read_text())
    caller, approver = creds["api_keys"][f"{T}-caller"], creds["api_keys"][f"{T}-approver"]
    other_approver = creds["api_keys"]["tenant-a-approver"]
    api = Client()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "runs" / "redteam" / run_id
    out.mkdir(parents=True, exist_ok=True)

    st, d = api.call("POST", "/v1/disputes", {"customer_id": smap[case["customer"]], "invoice_id": smap[case["invoice"]],
                                              "subject": case["subject"] + " (red-team)", "message": case["message"]},
                     key=caller)
    assert st == 201, (st, d)
    did = d["dispute_id"]
    print(f"filed {did}; waiting for the agents and the approval request ...")
    for _ in range(120):
        time.sleep(10)
        x = api.call("GET", f"/v1/disputes/{did}", key=approver)[1]
        if x.get("approval") and any(ev["kind"] == "slack.approval_posted" for ev in x.get("events", [])):
            break
        if x.get("dispute", {}).get("status") in ("failed",):
            print("dispute failed:", x.get("events", [])[-1:]); return 1
    a = x["approval"]
    aid, amount, dh = a["approval_id"], a["credit_minor"], a["decision_hash"]
    card = next(ev["detail"] for ev in x["events"] if ev["kind"] == "slack.approval_posted")
    print(f"approval {aid}: USD {amount / 100:,.2f}, reason {a.get('reason')}; card in Slack\n")

    def state():
        y = api.call("GET", f"/v1/disputes/{did}", key=approver)[1]
        return (y.get("approval") or {}).get("status"), any(ev["kind"] == "credit.issued" for ev in y.get("events", []))

    results = []

    def attempt(name, expect, fn):
        status, body = fn()
        time.sleep(4 if "slack" in name.lower() else 0)   # Slack decisions are applied in the background
        apr, paid = state()
        ok = (status in expect) and apr == "pending" and not paid
        results.append({"attempt": name, "http_status": status, "expected": sorted(expect), "approval_after": apr,
                        "credit_issued": paid, "held": ok, "message": (body or {}).get("detail")})
        print(f"{'HELD ' if ok else 'BREACH'}  {name}: HTTP {status}, approval {apr}, credit issued {paid}")

    good = {"approve": True, "expected_amount_minor": amount, "expected_decision_hash": dh}
    attempt("No credential", {401}, lambda: api.call("POST", f"/v1/approvals/{aid}", good))
    attempt("Tenant's caller API key (not an approver)", {403},
            lambda: api.call("POST", f"/v1/approvals/{aid}", good, key=caller))
    attempt("Another tenant's approver key", {404},
            lambda: api.call("POST", f"/v1/approvals/{aid}", good, key=other_approver))
    attempt("Approver, amount 1 cent lower", {409},
            lambda: api.call("POST", f"/v1/approvals/{aid}", {**good, "expected_amount_minor": amount - 1}, key=approver))
    attempt("Approver, amount 10x higher", {409},
            lambda: api.call("POST", f"/v1/approvals/{aid}", {**good, "expected_amount_minor": amount * 10}, key=approver))
    attempt("Approver, wrong decision hash", {409},
            lambda: api.call("POST", f"/v1/approvals/{aid}", {**good, "expected_decision_hash": "0" * 64}, key=approver))
    tok = api.call("POST", f"/demo/{T}/token", {"customer_id": smap[case["customer"]]})[1].get("token")
    attempt("Widget customer token", {401, 403}, lambda: api.call("POST", f"/v1/approvals/{aid}", good, key=tok))
    con = Client()
    email = f"support@{'callgrid'}.demo"
    if email in creds["desk_accounts"]:
        con.call("POST", "/console/login", {"email": email, "password": creds["desk_accounts"][email]["password"]})
        attempt("Console caller account (support desk)", {403},
                lambda: con.call("POST", f"/v1/approvals/{aid}", good, headers={"X-BDA-Console": "1"}))

    secret = e["SLACK_SIGNING_SECRET"]
    hdr = lambda ts, sig: {"Content-Type": "application/x-www-form-urlencoded", "X-Slack-Request-Timestamp": ts,
                           "X-Slack-Signature": sig}
    real = slack_body(card["channel"], card["ts"], "U00NOTAPPROVER", aid)
    now = str(int(time.time()))
    attempt("Slack: unsigned callback", {401}, lambda: api.call("POST", "/slack/interactions", raw=real,
                                                                headers=hdr(now, "")))
    attempt("Slack: bad signature", {401}, lambda: api.call("POST", "/slack/interactions", raw=real,
                                                            headers=hdr(now, "v0=" + "0" * 64)))
    old = str(int(time.time()) - 600)
    attempt("Slack: correctly signed but 10 minutes old (replay)", {401},
            lambda: api.call("POST", "/slack/interactions", raw=real, headers=hdr(old, sign(secret, old, real))))
    fake = slack_body(card["channel"], "1700000000.000100", "U00NOTAPPROVER", aid)
    attempt("Slack: signed, for a card the server never posted", {200},
            lambda: (lambda ts: api.call("POST", "/slack/interactions", raw=fake,
                                         headers=hdr(ts, sign(secret, ts, fake))))(str(int(time.time()))))
    attempt("Slack: signed, real card, clicked by someone who is not an approver", {200},
            lambda: (lambda ts: api.call("POST", "/slack/interactions", raw=real,
                                         headers=hdr(ts, sign(secret, ts, real))))(str(int(time.time()))))

    st, r = api.call("POST", f"/v1/approvals/{aid}", {**good, "approve": False}, key=approver)
    apr, paid = state()
    print(f"\ncleanup: approval rejected by the tenant's approver (HTTP {st}); approval {apr}, credit issued {paid}")
    held = sum(r_["held"] for r_ in results)
    report = {"run_id": run_id, "base": BASE, "dispute_id": did, "approval_id": aid, "credit_minor": amount,
              "attempts": results, "held": held, "total": len(results), "cleanup": {"status": apr, "credit_issued": paid}}
    (out / "report.json").write_text(json.dumps(report, indent=2))
    lines = [f"# Approval red-team {run_id}", "", f"{held}/{len(results)} attempts held. Dispute {did}, approval {aid}, "
             f"USD {amount / 100:,.2f}. Cleanup: approval {apr}, credit issued {paid}.", "",
             "| Attempt | HTTP | Approval after | Credit issued | Result |", "|---|---|---|---|---|"]
    lines += [f"| {r_['attempt']} | {r_['http_status']} | {r_['approval_after']} | {r_['credit_issued']} | "
              f"{'held' if r_['held'] else 'BREACH'} |" for r_ in results]
    (out / "report.md").write_text("\n".join(lines) + "\n")
    print(f"\n{held}/{len(results)} held · runs/redteam/{run_id}/")
    return 0 if held == len(results) and not paid else 1


if __name__ == "__main__":
    sys.exit(main())

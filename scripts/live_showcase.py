"""Live end-to-end showcase: 12 scenarios, 3 tenants, 4 front ends, against the deployed service.

Run on the Mac (it reads the git-ignored .frontends_credentials.json and .env; it prints no secrets):

    python scripts/live_showcase.py                        # all 12
    python scripts/live_showcase.py --only S-A1,S-A4       # a subset
    python scripts/live_showcase.py --skip S-C3            # e.g. one filed by hand in the browser

Each scenario enters through its own front end, exactly as that front end calls the API:
  rest     tenant API key (caller role)                       POST /v1/disputes
  console  the tenant's desk login (approver), session cookie   POST /v1/disputes  (+ X-BDA-Console)
  widget   customer token from the tenant's demo host page      POST /v1/widget/disputes
Approvals: approve_in=console is decided by this runner through the console session; approve_in=slack waits for a
person to click Approve or Reject on the card in Slack.

Expected outcomes come from data/synthetic/gold/showcase_gold.json. Whether a credit needs approval depends on the
day it is filed, so the expected route is computed from the tenant's policy at filing time. Verdicts are read
from the API; the report goes to runs/showcase/<run id>/ (report.json, report.md). About 3 cents per scenario.
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "synthetic"
DEFAULT_BASE = "https://bda-api-2qhub6z6ea-el.a.run.app"
SLUG = {"tenant-a": "seatwise", "tenant-b": "callgrid", "tenant-c": "annualis"}
POL = json.loads((DATA / "policies.json").read_text())


class Client:
    def __init__(self, base: str):
        self.base = base
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def call(self, method, path, body=None, key=None, console=False):
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if key:
            h["Authorization"] = f"Bearer {key}"
        if console and method != "GET":
            h["X-BDA-Console"] = "1"
        req = urllib.request.Request(self.base + path, method=method, headers=h,
                                     data=json.dumps(body).encode() if body is not None else None)
        try:
            with self.op.open(req, timeout=90) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except ValueError:
                return e.code, {}


def expected_route(case, gold, inv_created: date) -> tuple[str, str | None]:
    if gold.get("expected_route"):
        return gold["expected_route"], None
    if not gold["credit_minor"]:
        return "no_credit", None
    p = POL[case["tenant"]]
    days = (date.today() - inv_created).days
    if days > p["refund_window_days"]:
        return "approval", "outside_refund_window"
    if gold["credit_minor"] > p["approval_limit_minor"]:
        return "approval", "above_approval_limit"
    return "auto_credit", None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default=DEFAULT_BASE)
    ap.add_argument("--only", default="")
    ap.add_argument("--skip", default="")
    ap.add_argument("--slack-wait-min", type=int, default=20)
    a = ap.parse_args()
    creds = json.loads((ROOT / ".frontends_credentials.json").read_text())
    cases = json.loads((DATA / "disputes/showcase_set.json").read_text())
    gold = {g["dispute_id"]: g for g in json.loads((DATA / "gold/showcase_gold.json").read_text())}
    maps = {t: json.loads((ROOT / f"data/stripe/{t}_map.json").read_text()) for t in SLUG}
    invoices = {t: {i["id"]: i for i in json.loads((DATA / f"{t}/invoices.json").read_text())} for t in SLUG}
    only = {x for x in a.only.split(",") if x}
    skip = {x for x in a.skip.split(",") if x}
    cases = [c for c in cases if (not only or c["dispute_id"] in only) and c["dispute_id"] not in skip]
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "runs" / "showcase" / run_id
    out.mkdir(parents=True, exist_ok=True)

    approver_key = {t: creds["api_keys"][f"{t}-approver"] for t in SLUG}
    consoles = {}

    def console(t) -> Client:
        if t not in consoles:
            c = Client(a.base)
            email = f"ops@{SLUG[t]}.demo"
            st, _ = c.call("POST", "/console/login", {"email": email, "password": creds["desk_accounts"][email]["password"]})
            if st != 200:
                raise SystemExit(f"console sign-in for {t} failed ({st})")
            consoles[t] = c
        return consoles[t]

    api = Client(a.base)

    def file(case) -> str:
        t, sid_inv, sid_cus = case["tenant"], maps[case["tenant"]][case["invoice"]], maps[case["tenant"]][case["customer"]]
        body = {"invoice_id": sid_inv, "message": case["message"], "subject": case["subject"]}
        if case["front_end"] == "rest":
            st, d = api.call("POST", "/v1/disputes", {**body, "customer_id": sid_cus}, key=creds["api_keys"][f"{t}-caller"])
        elif case["front_end"] == "console":
            st, d = console(t).call("POST", "/v1/disputes", {**body, "customer_id": sid_cus}, console=True)
        else:
            st, tok = api.call("POST", f"/demo/{t}/token", {"customer_id": sid_cus})
            if st != 200:
                raise RuntimeError(f"demo token {st}")
            st, d = api.call("POST", "/v1/widget/disputes", body, key=tok["token"])
        if st != 201:
            raise RuntimeError(f"filing failed {st}: {d}")
        return d["dispute_id"]

    def detail(t, did):
        return api.call("GET", f"/v1/disputes/{did}", key=approver_key[t])[1]

    def wait_decided(t, did, timeout=1800):       # the service runs 4 disputes at a time; the rest queue
        t0 = time.time()
        while time.time() - t0 < timeout:
            x = detail(t, did)
            if x.get("dispute", {}).get("status") in ("decided", "failed"):
                return x
            time.sleep(10)
        return detail(t, did)

    def run(case):
        cid, t, g = case["dispute_id"], case["tenant"], gold[case["dispute_id"]]
        inv = invoices[t][case["invoice"]]
        exp_route, exp_reason = expected_route(case, g, date.fromisoformat(inv["created"]))
        rec = {"scenario": cid, "tenant": t, "front_end": case["front_end"], "approve_in": case.get("approve_in"),
               "expected": {"decision": g["decision"], "credit_minor": g["credit_minor"], "root_cause": g["root_cause"],
                            "route": exp_route, "approval_reason": exp_reason}}
        try:
            did = file(case)
        except Exception as e:
            rec.update(error=str(e), passed=False)
            print(f"{cid}: FILING FAILED {e}")
            return rec
        rec["dispute_id"] = did
        print(f"{cid} [{t} via {case['front_end']}]: filed {did}")
        x = wait_decided(t, did)
        dec, res = x.get("decision") or {}, x.get("result") or {}
        rec["actual"] = {"status": x["dispute"]["status"], "decision": dec.get("decision"),
                         "credit_minor": dec.get("credit_minor"), "root_cause": dec.get("root_cause"),
                         "route": dec.get("route"), "decision_status": dec.get("status")}
        rec["session_id"], rec["cost_cents"], rec["grader"] = res.get("session_id"), res.get("cost_cents"), res.get("grader")
        approval = x.get("approval")
        checks = {
            "decided": x["dispute"]["status"] == "decided",
            "decision": dec.get("decision") == g["decision"],
            # an already-credited invoice still carries the engine's amount; what matters is that nothing is paid again
            "amount": dec.get("credit_minor") == g["credit_minor"],
            "root_cause": dec.get("root_cause") == g["root_cause"],
            "route": dec.get("route") == exp_route,
            "helpdesk_ticket": any(l["system"] == "freshdesk" for l in x.get("links", [])),
        }
        if exp_route == "approval":
            checks["approval_reason"] = bool(approval) and approval.get("reason") == exp_reason
        if exp_route == "approval" and approval:
            want = case.get("approval_action", "approve")
            if case.get("approve_in") == "console":
                st, r = console(t).call("POST", f"/v1/approvals/{approval['approval_id']}", {
                    "approve": want == "approve", "expected_amount_minor": approval["credit_minor"],
                    "expected_decision_hash": approval["decision_hash"]}, console=True)
                print(f"{cid}: {want}d in the console ({st})")
            elif case.get("approve_in") == "slack":
                print(f"\n>>> {cid}: in Slack #billing-approvals, click {want.upper()} on the card for {did} "
                      f"(USD {approval['credit_minor'] / 100:,.2f}). Waiting up to {a.slack_wait_min} min...\n")
            t0 = time.time()
            while time.time() - t0 < a.slack_wait_min * 60:
                x = detail(t, did)
                if (x.get("approval") or {}).get("status") in ("approved", "rejected"):
                    break
                time.sleep(8)
            ap_ = x.get("approval") or {}
            checks["approval_decision"] = ap_.get("status") == ("approved" if want == "approve" else "rejected")
            checks["approved_where"] = (case["approve_in"] == "slack") == str(ap_.get("decided_by", "")).startswith("slack:")
            if case.get("approve_in") == "slack":   # read after the wait: the card is posted asynchronously
                checks["slack_card_posted"] = any(e["kind"] == "slack.approval_posted" for e in x.get("events", []))
            rec["approval"] = {k: ap_.get(k) for k in ("status", "decided_by", "decided_at")}
            time.sleep(5)
            x = detail(t, did)
        credit = next((e["detail"].get("credit") for e in x.get("events", []) if e["kind"] == "credit.issued"), None)
        should_pay = exp_route == "auto_credit" or (exp_route == "approval" and case.get("approval_action", "approve") == "approve")
        checks["money_moved_as_expected"] = bool(credit and str(credit.get("external_id", "")).startswith(("cn_", "re_"))) == should_pay
        rec["credit"] = credit
        if case["front_end"] == "widget":
            st, tok = api.call("POST", f"/demo/{t}/token", {"customer_id": maps[t][case["customer"]]})
            st, cv = api.call("GET", f"/v1/widget/disputes/{did}", key=tok["token"])
            checks["customer_sees_reply"] = st == 200 and bool(cv.get("reply"))
            checks["customer_sees_nothing_internal"] = "internal_note" not in json.dumps(cv) and "events" not in cv
        rec["timeline"] = [e["kind"] for e in x.get("events", [])]
        why = [e["detail"].get("reason") for e in x.get("events", []) if e["kind"] == "dispute.failed"]
        if why:
            rec["failure_reason"] = why[-1]
        rec["checks"], rec["passed"] = checks, all(checks.values())
        print(f"{cid}: {'PASS' if rec['passed'] else 'FAIL'}  route={dec.get('route')} credit={dec.get('credit_minor')} "
              f"cost={rec['cost_cents']}c  failed={[k for k, v in checks.items() if not v]}"
              + (f"\n    reason: {rec['failure_reason'][:300]}" if rec.get("failure_reason") else ""))
        return rec

    first = [c for c in cases if not c.get("after")]
    later = [c for c in cases if c.get("after")]
    print(f"run {run_id}: {len(cases)} scenarios against {a.base}\n")
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(run, first))
    for c in later:                       # e.g. S-A4 repeats S-A1 once it is credited
        results.append(run(c))

    passed = sum(r.get("passed", False) for r in results)
    cost = sum(float(r.get("cost_cents") or 0) for r in results)
    report = {"run_id": run_id, "base": a.base, "passed": passed, "total": len(results), "cost_cents": cost,
              "results": results}
    (out / "report.json").write_text(json.dumps(report, indent=2, default=str))
    lines = [f"# Live showcase {run_id}", "", f"{passed}/{len(results)} scenarios passed · USD {cost / 100:.2f}", "",
             "| Scenario | Tenant | Front end | Approval | Expected | Actual | Result |", "|---|---|---|---|---|---|---|"]
    for r in sorted(results, key=lambda r: r["scenario"]):
        e, ac = r["expected"], r.get("actual", {})
        lines.append(f"| {r['scenario']} | {r['tenant']} | {r['front_end']} | {r.get('approve_in') or '—'} | "
                     f"{e['route']} {e['credit_minor']} | {ac.get('route')} {ac.get('credit_minor')} | "
                     f"{'pass' if r.get('passed') else 'FAIL'} |")
    (out / "report.md").write_text("\n".join(lines) + "\n")
    print(f"\n{passed}/{len(results)} passed · USD {cost / 100:.2f} · runs/showcase/{run_id}/")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())

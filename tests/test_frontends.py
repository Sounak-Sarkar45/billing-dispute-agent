"""Area 5 · the four front ends on one agent and one set of tenants.

Full service (`bda.api.wiring.build`) over PostgreSQL as the application role. Two things come from outside:
  - the agent step replays a real recorded agent session from the 13 Dec evaluation run (its resolution.json,
    customer reply and internal note); everything after it is production code: validator, decision service,
    approvals, timeline, webhooks, helpdesk and Slack;
  - Slack, Freshdesk and the webhook receiver are httpx mock transports that record every request, so the tests
    check exactly what would be sent. The live services are exercised in the deployed end-to-end run.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import shutil
import time
import urllib.parse
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from bda.api import auth
from bda.api.app import Settings
from bda.api.wiring import build
from bda.decisions.service import DryRunWriter
from bda.decisions.store import PgStore
from bda.engine import JsonBillingSource, load_policies
from bda.integrations import webhooks
from bda.orchestrator.run_dispute import validate_decision

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "synthetic"
RECORDED = ROOT / "runs" / "disputes" / "20261213T114936Z"
POL = load_policies(DATA)
SRC = {t: JsonBillingSource(DATA, t, POL[t]) for t in POL}
INPUTS = {x["dispute_id"]: x for x in json.loads((DATA / "disputes/test_set.json").read_text())}
SLACK_SECRET = "slack-signing-secret-for-tests"
SERVER_SECRET = "s" * 40
PRIV, PUB = auth.new_widget_keypair()
OTHER_PRIV, _ = auth.new_widget_keypair()


def key(n):
    return f"bda_test_{n}_" + hashlib.sha256(n.encode()).hexdigest()[:24]


class Outside:
    """Records every outbound HTTP request; answers like Slack, Freshdesk and a webhook receiver."""

    def __init__(self):
        self.calls, self.fail_freshdesk, self.ts = [], False, 0

    def __call__(self, req: httpx.Request) -> httpx.Response:
        body = req.content.decode() if req.content else ""
        self.calls.append({"method": req.method, "url": str(req.url), "body": body, "headers": dict(req.headers)})
        host, path = req.url.host, req.url.path
        if host == "slack.com":
            self.ts += 1
            return httpx.Response(200, json={"ok": True, "channel": "C_APPROVALS", "ts": f"1700000000.{self.ts:06d}"})
        if host == "hooks.slack.com":
            return httpx.Response(200, text="ok")
        if host.endswith(".freshdesk.com"):
            if self.fail_freshdesk:
                return httpx.Response(500, text="freshdesk down")
            return httpx.Response(201, json={"id": 4242} if path.endswith("/tickets") else {})
        if host == "receiver.example.org":
            return httpx.Response(200, text="ok")
        return httpx.Response(404)

    def to(self, host_part):
        return [c for c in self.calls if host_part in c["url"]]


def replay(decisions):
    """Agent step: a recorded real session for the same invoice; the rest is the production code path."""
    def run(d, src, out):
        rec = next(RECORDED / x["dispute_id"] for x in INPUTS.values() if x["invoice"] == d["invoice"])
        res = json.loads((rec / "resolution.json").read_text())
        for f in ("customer_reply.md", "internal_note.md"):
            shutil.copy(rec / f, out / f)
        s = json.loads((rec / "summary.json").read_text())
        val = validate_decision(src, d, res, {f: (rec / f).read_text() for f in ("customer_reply.md", "internal_note.md")})
        action = decisions.record(src, d, res, val, s["session_id"]) if val["pass"] else None
        return {"session_id": s["session_id"], "stop_reason": s["stop_reason"], "resolution": res, "validator": val,
                "decision_action": action, "outcome_evaluations": s["outcome_evaluations"], "usage": s["usage"],
                "tokens_by_agent": s.get("tokens_by_agent"), "elapsed_s": s["elapsed_s"]}
    return run


@pytest.fixture
def svc(pg):
    import psycopg
    owner, app_dsn = pg.database()
    with psycopg.connect(owner, autocommit=True) as c:
        for n, t, role in [("a_caller", "tenant-a", "caller"), ("a_approver", "tenant-a", "approver"),
                           ("b_caller", "tenant-b", "caller")]:
            c.execute("INSERT INTO api_keys (key_sha256, tenant_id, role, label) VALUES (%s,%s,%s,%s)",
                      (hashlib.sha256(key(n).encode()).hexdigest(), t, role, n))
        for email, t, role in [("ops@seatwise.test", "tenant-a", "approver"), ("agent@seatwise.test", "tenant-a", "caller"),
                               ("ops@callgrid.test", "tenant-b", "approver")]:
            c.execute("INSERT INTO console_users VALUES (%s,%s,%s,%s,%s,now())",
                      (email, t, role, auth.hash_password("correct horse"), email.split("@")[0]))
        c.execute("INSERT INTO widget_keys (key_id, tenant_id, public_key) VALUES ('wk_a1','tenant-a',%s)", (PUB,))
        c.execute("INSERT INTO tenant_settings (tenant_id, freshdesk_domain, freshdesk_key_ref, slack_channel, "
                  "widget_origins) VALUES ('tenant-a','gwc.freshdesk.com','fd_main','C_APPROVALS',"
                  "'[\"https://app.seatwise.test\"]'), ('tenant-b', NULL, NULL, 'C_APPROVALS', '[]')")
        c.execute("INSERT INTO slack_approvers VALUES ('tenant-a','U_A_OPS','Asha (Seatwise ops)'),"
                  "('tenant-b','U_B_OPS','Bilal (Callgrid ops)')")
    store = PgStore(app_dsn)
    pg.stores.append(store)
    outside = Outside()
    http = httpx.Client(transport=httpx.MockTransport(outside))
    writers = {t: DryRunWriter() for t in POL}
    s = build(store, SRC, writers, Settings(server_secret=SERVER_SECRET, slack_signing_secret=SLACK_SECRET,
                                            secure_cookies=False, demo_widget_keys={"tenant-a": ("wk_a1", PRIV)}),
              replay, slack_token="xoxb-test", freshdesk_keys={"fd_main": "fdkey"}, http=http, webhook_backoff_s=0.01)
    s.outside, s.writers, s.client = outside, writers, TestClient(s.app)
    yield s
    s.runner.pool.shutdown(wait=True)
    s.hub._q.shutdown(wait=True)


def wait_done(s, tenant, did, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        r = s.store.one(tenant, "SELECT status FROM disputes WHERE tenant_id=? AND dispute_id=?", tenant, did)
        if r and r["status"] in ("decided", "failed"):
            s.hub.flush()
            return r["status"]
        time.sleep(0.05)
    raise AssertionError("dispute did not finish")


def file_rest(s, dispute, who="a_caller"):
    d = INPUTS[dispute]
    r = s.client.post("/v1/disputes", headers={"Authorization": f"Bearer {key(who)}"},
                      json={"customer_id": d["customer"], "invoice_id": d["invoice"], "message": d["message"]})
    assert r.status_code == 201, r.text
    return r.json()["dispute_id"]


def kinds(s, tenant, did):
    return [e["kind"] for e in s.store.all(tenant, "SELECT kind FROM dispute_events WHERE tenant_id=? AND dispute_id=? "
                                           "ORDER BY event_id", tenant, did)]


def slack_click(s, action, value, ts, user, secret=SLACK_SECRET, now=None):
    payload = {"type": "block_actions", "user": {"id": user}, "channel": {"id": "C_APPROVALS"},
               "container": {"message_ts": ts, "channel_id": "C_APPROVALS"},
               "response_url": "https://hooks.slack.com/actions/T/1/x",
               "actions": [{"action_id": action, "value": value}]}
    body = "payload=" + urllib.parse.quote(json.dumps(payload))
    ts_h = str(int(now or time.time()))
    sig = "v0=" + hmac.new(secret.encode(), f"v0:{ts_h}:{body}".encode(), hashlib.sha256).hexdigest()
    return s.client.post("/slack/interactions", content=body, headers={
        "Content-Type": "application/x-www-form-urlencoded", "X-Slack-Request-Timestamp": ts_h, "X-Slack-Signature": sig})


def wait_for(cond, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


# ---------------------------------------------------------------- REST API + webhooks + helpdesk
def test_rest_dispute_auto_credit_end_to_end(svc):
    hook = svc.client.post("/v1/webhooks", headers={"Authorization": f"Bearer {key('a_approver')}"},
                           json={"url": "https://receiver.example.org/bda", "events": list(webhooks.EVENTS)})
    assert hook.status_code == 201
    secret = hook.json()["secret"]
    did = file_rest(svc, "D-A01")
    assert wait_done(svc, "tenant-a", did) == "decided"

    detail = svc.client.get(f"/v1/disputes/{did}", headers={"Authorization": f"Bearer {key('a_caller')}"}).json()
    assert detail["decision"]["credit_minor"] == 468 and detail["decision"]["route"] == "auto_credit"
    assert detail["result"]["customer_reply"] and detail["result"]["internal_note"]
    assert len(svc.writers["tenant-a"].calls) == 1 and svc.writers["tenant-a"].calls[0]["amount"] == 468
    k = kinds(svc, "tenant-a", did)
    for want in ["dispute.filed", "helpdesk.ticket_created", "agents.started", "agents.finished", "dispute.decided",
                 "credit.issued", "helpdesk.updated", "webhooks.sent"]:
        assert want in k, (want, k)

    # webhooks: every public event delivered once, signed, verifiable with the secret shown at registration
    got = svc.outside.to("receiver.example.org")
    events = [json.loads(c["body"])["event"] for c in got]
    assert events == ["dispute.filed", "dispute.decided", "credit.issued"]
    for c in got:
        assert webhooks.verify(secret, c["body"].encode(), c["headers"]["x-bda-signature"])
        assert not webhooks.verify("whsec_wrong", c["body"].encode(), c["headers"]["x-bda-signature"])
        assert json.loads(c["body"])["tenant"] == "tenant-a"

    # helpdesk: ticket created, private note + public reply, resolved
    fd = svc.outside.to("freshdesk.com")
    assert [(c["method"], c["url"].split("/api/v2")[1]) for c in fd] == [
        ("POST", "/tickets"), ("POST", "/tickets/4242/notes"), ("POST", "/tickets/4242/reply"), ("PUT", "/tickets/4242")]
    assert json.loads(fd[0]["body"])["tags"] == ["billing-dispute", "tenant-a", did]
    assert json.loads(fd[-1]["body"]) == {"status": 4}
    assert svc.outside.to("slack.com/api") == []                     # no approval needed, no card


def test_failed_helpdesk_does_not_block_the_dispute(svc):
    svc.outside.fail_freshdesk = True
    did = file_rest(svc, "D-A01")
    assert wait_done(svc, "tenant-a", did) == "decided"
    k = kinds(svc, "tenant-a", did)
    assert "helpdesk.error" in k and "dispute.decided" in k and "credit.issued" in k


def test_webhook_failures_are_retried_and_recorded(svc, monkeypatch):
    svc.client.post("/v1/webhooks", headers={"Authorization": f"Bearer {key('a_approver')}"},
                    json={"url": "https://down.example.org/x", "events": ["dispute.filed"]})
    did = file_rest(svc, "D-A01")
    wait_done(svc, "tenant-a", did)
    d = svc.client.get("/v1/webhooks/deliveries", headers={"Authorization": f"Bearer {key('a_approver')}"}).json()
    row = next(x for x in d["deliveries"] if x["event"] == "dispute.filed")
    assert row["delivered"] is False and row["attempts"] == 1 and row["status_code"] == 404   # 4xx: not retried


# ---------------------------------------------------------------- Slack approvals
def test_slack_approval_end_to_end(svc):
    did = file_rest(svc, "D-A04")                                      # 140.00 > tenant-a limit 50.00
    assert wait_done(svc, "tenant-a", did) == "decided"
    post = svc.outside.to("slack.com/api/chat.postMessage")
    assert len(post) == 1
    card = json.loads(post[0]["body"])
    apr = svc.store.one("tenant-a", "SELECT * FROM approvals WHERE dispute_id=?", did)
    assert card["channel"] == "C_APPROVALS" and apr["approval_id"] in json.dumps(card["blocks"])
    assert svc.writers["tenant-a"].calls == []                         # nothing issued before a person approves

    assert slack_click(svc, "approve", apr["approval_id"], "1700000000.000001", "U_A_OPS").status_code == 200
    assert wait_for(lambda: len(svc.writers["tenant-a"].calls) == 1)
    svc.hub.flush()
    assert svc.writers["tenant-a"].calls[0]["amount"] == 14000
    upd = svc.outside.to("chat.update")
    assert upd and "Approved" in upd[-1]["body"] and "U_A_OPS" in upd[-1]["body"]
    k = kinds(svc, "tenant-a", did)
    assert "slack.approval_posted" in k and "approval.decided" in k and "credit.issued" in k
    assert json.loads(svc.outside.to("freshdesk.com")[-1]["body"]) == {"status": 4}       # ticket resolved
    # the first reply said "pending review": the customer is told the outcome, everywhere
    fd_reply = [c for c in svc.outside.to("freshdesk.com") if c["url"].endswith("/reply")][-1]
    assert "has approved the correction" in fd_reply["body"] and "140.00" in fd_reply["body"]
    cust = INPUTS["D-A04"]["customer"]
    view = svc.client.get(f"/v1/widget/disputes/{did}", headers=widget_auth(cust)).json()
    assert "has approved the correction" in view["followup"] and "credit note" in view["followup"]


def test_slack_refuses_bad_signature_wrong_user_and_forged_value(svc):
    did = file_rest(svc, "D-A04")
    wait_done(svc, "tenant-a", did)
    apr = svc.store.one("tenant-a", "SELECT * FROM approvals WHERE dispute_id=?", did)
    ts = "1700000000.000001"
    assert slack_click(svc, "approve", apr["approval_id"], ts, "U_A_OPS", secret="wrong").status_code == 401
    assert slack_click(svc, "approve", apr["approval_id"], ts, "U_A_OPS", now=time.time() - 600).status_code == 401
    slack_click(svc, "approve", apr["approval_id"], ts, "U_B_OPS")       # tenant-b's approver, tenant-a's card
    slack_click(svc, "approve", "apr_forged", ts, "U_A_OPS")             # value not the one this card was posted for
    slack_click(svc, "approve", apr["approval_id"], "1700000000.999999", "U_A_OPS")   # unknown message
    assert wait_for(lambda: len(svc.outside.to("hooks.slack.com")) == 3)
    assert svc.writers["tenant-a"].calls == []
    assert svc.store.one("tenant-a", "SELECT status FROM approvals WHERE dispute_id=?", did)["status"] == "pending"
    texts = [json.loads(c["body"])["text"] for c in svc.outside.to("hooks.slack.com")]
    assert any("not an approver" in t for t in texts) and sum("not recognised" in t for t in texts) == 2


def test_approval_in_console_updates_the_slack_card(svc):
    did = file_rest(svc, "D-A04")
    wait_done(svc, "tenant-a", did)
    apr = svc.store.one("tenant-a", "SELECT * FROM approvals WHERE dispute_id=?", did)
    c = svc.client
    c.post("/console/login", json={"email": "ops@seatwise.test", "password": "correct horse"})
    r = c.post(f"/v1/approvals/{apr['approval_id']}", headers={"X-BDA-Console": "1"}, json={
        "approve": False, "expected_amount_minor": apr["credit_minor"], "expected_decision_hash": apr["decision_hash"]})
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    svc.hub.flush()
    assert "Rejected" in svc.outside.to("chat.update")[-1]["body"]
    assert "Decided in console" in svc.outside.to("chat.postMessage")[-1]["body"]
    assert svc.writers["tenant-a"].calls == []
    fd_reply = [x for x in svc.outside.to("freshdesk.com") if x["url"].endswith("/reply")][-1]
    assert "did not approve" in fd_reply["body"]
    staff = c.get(f"/v1/disputes/{did}").json()
    assert "did not approve" in staff["followup"] and "has approved" not in staff["followup"]
    view = c.get(f"/v1/widget/disputes/{did}", headers=widget_auth(INPUTS["D-A04"]["customer"])).json()
    assert "did not approve" in view["followup"]


# ---------------------------------------------------------------- support console
def test_console_login_session_and_csrf(svc):
    c = svc.client
    assert c.post("/console/login", json={"email": "ops@seatwise.test", "password": "nope"}).status_code == 401
    assert c.post("/console/login", json={"email": "nobody@x.test", "password": "nope"}).status_code == 401
    r = c.post("/console/login", json={"email": "OPS@seatwise.test", "password": "correct horse"})
    assert r.status_code == 200 and r.json()["tenant"] == "tenant-a"
    assert c.get("/console/session").json()["role"] == "approver"
    d = INPUTS["D-A01"]
    body = {"customer_id": d["customer"], "invoice_id": d["invoice"], "message": "please check"}
    assert c.post("/v1/disputes", json=body).status_code == 403                         # no console header: CSRF guard
    r = c.post("/v1/disputes", json=body, headers={"X-BDA-Console": "1"})
    assert r.status_code == 201
    assert c.get(f"/v1/disputes/{r.json()['dispute_id']}").json()["dispute"]["channel"] == "console"
    b = INPUTS["D-B01"]
    assert c.post("/v1/disputes", headers={"X-BDA-Console": "1"},
                  json={"customer_id": b["customer"], "invoice_id": b["invoice"], "message": "x"}).status_code == 404
    tok = c.cookies.get("bda_session")
    body_, mac = tok.split(".")
    forged = auth._b64e(json.dumps({**json.loads(auth._b64d(body_)), "t": "tenant-b"}).encode())
    c.cookies.clear()
    c.cookies.set("bda_session", f"{forged}.{mac}")
    assert c.get("/v1/disputes").status_code == 401                                      # tampered cookie
    c.post("/console/logout")


def test_console_caller_cannot_approve(svc):
    c = svc.client
    c.post("/console/login", json={"email": "agent@seatwise.test", "password": "correct horse"})
    assert c.get("/v1/approvals").status_code == 403


# ---------------------------------------------------------------- in-app widget
def widget_auth(customer, priv=PRIV, kid="wk_a1", ttl=600, now=None):
    return {"Authorization": "Bearer " + auth.sign_widget_token(priv, kid, customer, ttl_s=ttl, now=now)}


def test_widget_customer_sees_and_disputes_only_own_invoices(svc):
    me, other = INPUTS["D-A01"]["customer"], INPUTS["D-A04"]["customer"]
    inv = svc.client.get("/v1/widget/invoices", headers=widget_auth(me)).json()["invoices"]
    assert inv and all(SRC["tenant-a"].invoice(i["id"])["customer"] == me for i in inv)
    r = svc.client.post("/v1/widget/disputes", headers=widget_auth(me),
                        json={"invoice_id": INPUTS["D-A01"]["invoice"], "message": INPUTS["D-A01"]["message"]})
    assert r.status_code == 201
    did = r.json()["dispute_id"]
    assert wait_done(svc, "tenant-a", did) == "decided"
    mine = svc.client.get(f"/v1/widget/disputes/{did}", headers=widget_auth(me)).json()
    assert mine["reply"] and mine["outcome"]["credit_minor"] == 468
    assert "internal_note" not in json.dumps(mine) and "result" not in mine and "events" not in mine
    assert svc.client.get(f"/v1/widget/disputes/{did}", headers=widget_auth(other)).status_code == 404
    r = svc.client.post("/v1/widget/disputes", headers=widget_auth(me),
                        json={"invoice_id": INPUTS["D-A04"]["invoice"], "message": "not mine"})
    assert r.status_code == 404
    assert svc.client.post("/v1/widget/disputes", headers=widget_auth(me),
                           json={"invoice_id": INPUTS["D-A01"]["invoice"], "message": "x",
                                 "tenant_id": "tenant-b"}).status_code == 422                  # unknown fields refused
    assert svc.store.one("tenant-a", "SELECT channel FROM disputes WHERE dispute_id=?", did)["channel"] == "widget"


def test_widget_rejects_bad_tokens(svc):
    me = INPUTS["D-A01"]["customer"]
    for h in [widget_auth(me, priv=OTHER_PRIV), widget_auth(me, kid="wk_unknown"),
              widget_auth(me, now=int(time.time()) - 3600), widget_auth(me, ttl=3600), {"Authorization": "Bearer x.y"},
              {}]:
        assert svc.client.get("/v1/widget/invoices", headers=h).status_code == 401


def test_widget_page_framing_policy(svc):
    assert svc.client.get("/widget/?tenant=tenant-a").headers["content-security-policy"] == \
        "frame-ancestors 'self' https://app.seatwise.test"
    assert svc.client.get("/widget/?tenant=tenant-b").headers["content-security-policy"] == "frame-ancestors 'self'"
    assert svc.client.get("/widget/").headers["content-security-policy"] == "frame-ancestors 'self'"


# ---------------------------------------------------------------- shared
def test_daily_limit_protects_credit(svc):
    import psycopg
    with psycopg.connect(svc.store._dsn.replace("user=bda_app", "user=postgres"), autocommit=True) as c:
        c.execute("UPDATE tenant_settings SET daily_dispute_limit=1 WHERE tenant_id='tenant-a'")
    file_rest(svc, "D-A01")
    d = INPUTS["D-A01"]
    r = svc.client.post("/v1/disputes", headers={"Authorization": f"Bearer {key('a_caller')}"},
                        json={"customer_id": d["customer"], "invoice_id": d["invoice"], "message": "again"})
    assert r.status_code == 429


def test_same_agent_and_tenants_across_front_ends(svc):
    """One dispute per channel; every one is decided by the same runner and decision service, under tenant-a."""
    c = svc.client
    rest = file_rest(svc, "D-A01")
    c.post("/console/login", json={"email": "agent@seatwise.test", "password": "correct horse"})
    d = INPUTS["D-A01"]
    con = c.post("/v1/disputes", headers={"X-BDA-Console": "1"},
                 json={"customer_id": d["customer"], "invoice_id": d["invoice"], "message": d["message"]}).json()["dispute_id"]
    c.post("/console/logout")
    wid = c.post("/v1/widget/disputes", headers=widget_auth(d["customer"]),
                 json={"invoice_id": d["invoice"], "message": d["message"]}).json()["dispute_id"]
    for did in (rest, con, wid):
        assert wait_done(svc, "tenant-a", did) == "decided"
    rows = {r["dispute_id"]: r for r in svc.store.all("tenant-a", "SELECT d.dispute_id, d.channel, x.credit_minor, "
                                                      "r.session_id FROM disputes d JOIN decisions x USING (tenant_id, "
                                                      "dispute_id) JOIN dispute_results r USING (tenant_id, dispute_id)")}
    assert {rows[i]["channel"] for i in (rest, con, wid)} == {"rest", "console", "widget"}
    routes = sorted(svc.store.one("tenant-a", "SELECT route FROM decisions WHERE dispute_id=?", i)["route"]
                    for i in (rest, con, wid))
    assert routes == ["already_credited", "already_credited", "auto_credit"]
    assert len(svc.writers["tenant-a"].calls) == 1          # one billing error, three channels: paid once
    # the repeat disputes must not tell the customer about a (second) credit being applied
    for did in (rest, con, wid):
        route = svc.store.one("tenant-a", "SELECT route FROM decisions WHERE dispute_id=?", did)["route"]
        r = svc.store.one("tenant-a", "SELECT customer_reply, internal_note FROM dispute_results WHERE dispute_id=?", did)
        if route == "already_credited":
            assert "already corrected" in r["customer_reply"] and "no further credit" in r["customer_reply"]
            assert "replaced by the decision service" in r["internal_note"]
            view = c.get(f"/v1/widget/disputes/{did}", headers=widget_auth(d["customer"])).json()
            assert "already corrected" in view["reply"]
        else:
            assert "already corrected" not in (r["customer_reply"] or "")


def test_demo_host_lists_every_customer_with_name_and_brand(svc):
    """The demo page's customer menu must include every customer (the showcase customers were cut off at 12)."""
    got = svc.client.get("/demo/tenant-a/customers").json()["customers"]
    ids = {c["id"] for c in SRC["tenant-a"].customers()}
    assert {c["id"] for c in got} == ids and len(got) == len(ids)
    names = [c["name"] or c["id"] for c in got]
    assert names == sorted(names, key=str.lower)
    page = svc.client.get("/demo/tenant-a").text
    assert "Seatwise" in page and "{{" not in page


def test_missed_followups_catch_up_once(svc):
    """Approvals decided before follow-ups existed: the catch-up script tells those customers once, marked late."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("smf", Path(__file__).resolve().parents[1] / "scripts/send_missed_followups.py")
    smf = importlib.util.module_from_spec(spec); spec.loader.exec_module(smf)
    did = file_rest(svc, "D-A04")
    wait_done(svc, "tenant-a", did)
    apr = svc.store.one("tenant-a", "SELECT * FROM approvals WHERE dispute_id=?", did)
    c = svc.client
    c.post("/console/login", json={"email": "ops@seatwise.test", "password": "correct horse"})
    assert c.post(f"/v1/approvals/{apr['approval_id']}", headers={"X-BDA-Console": "1"}, json={
        "approve": False, "expected_amount_minor": apr["credit_minor"],
        "expected_decision_hash": apr["decision_hash"]}).status_code == 200
    svc.hub.flush()
    with svc.store.tx("tenant-a") as db:      # make it look like a decision recorded before this change
        db.execute("UPDATE dispute_events SET detail = detail - 'customer_followup' "
                   "WHERE tenant_id=? AND dispute_id=? AND kind='approval.decided'", ("tenant-a", did))
    assert svc.client.get(f"/v1/widget/disputes/{did}", headers=widget_auth(INPUTS["D-A04"]["customer"])).json()["followup"] is None
    assert smf.catch_up(svc.store, svc.hub, send=False) == 1           # dry run sends nothing
    assert "customer.followup" not in kinds(svc, "tenant-a", did)
    before = len([x for x in svc.outside.to("freshdesk.com") if x["url"].endswith("/reply")])
    assert smf.catch_up(svc.store, svc.hub, send=True) == 1
    svc.hub.flush()
    replies = [x for x in svc.outside.to("freshdesk.com") if x["url"].endswith("/reply")]
    assert len(replies) == before + 1 and "did not approve" in replies[-1]["body"]
    view = svc.client.get(f"/v1/widget/disputes/{did}", headers=widget_auth(INPUTS["D-A04"]["customer"])).json()
    assert "did not approve" in view["followup"]
    ev = svc.store.one("tenant-a", "SELECT detail FROM dispute_events WHERE dispute_id=? AND kind='customer.followup'", did)
    det = ev["detail"] if isinstance(ev["detail"], dict) else json.loads(ev["detail"])
    assert det["late"] is True
    assert smf.catch_up(svc.store, svc.hub, send=True) == 0           # never twice

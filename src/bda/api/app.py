"""Dispute API: the single entry point for every front end (Tenancy invariant T1).

    REST API         Authorization: Bearer <tenant API key>               /v1/...
    Support console  staff login -> signed session cookie                 /console/, /v1/... (cookie + X-BDA-Console)
    Dispute widget   customer token signed by the tenant (Ed25519)        /widget/, /v1/widget/...
    Slack approvals  Slack-signed interaction callbacks                   /slack/interactions
    Helpdesk         outbound: Freshdesk tickets and signed webhooks      (runner hub)

The tenant always comes from a credential: API key hash, session cookie signed by this server, widget token
signed by the tenant's key, or this server's record of the Slack message it posted. Tenant fields in a body are
ignored and logged. Every read and write goes through the store with that tenant, so PostgreSQL row-level
security applies underneath. Another tenant's object answers exactly like a missing one (404).
"""
from __future__ import annotations

import hashlib
import json
import logging
import threading
import urllib.parse
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from bda.api import auth
from bda.decisions.service import PolicyViolation
from bda.decisions.store import now
from bda.engine import NotFound
from bda.integrations import slack as slack_mod
from bda.integrations.webhooks import EVENTS, new_secret

log = logging.getLogger("bda.api")
WEB = Path(__file__).resolve().parents[1] / "web"
COOKIE = "bda_session"
# Fictional tenants for the labelled demo host pages only (name, billing model, brand colour).
DEMO_BRANDS = {"tenant-a": ("Seatwise", "Per seat, monthly in advance", "#3a4fb8"),
               "tenant-b": ("Callgrid", "Platform fee in advance, API usage in arrears", "#0f766e"),
               "tenant-c": ("Annualis", "Annual plan, New York sales tax", "#7c3aed")}


def _audit(event: str, **kw) -> None:
    log.info(json.dumps({"event": event, **kw}, sort_keys=True, default=str))


@dataclass
class Settings:
    server_secret: str
    slack_signing_secret: str | None = None
    secure_cookies: bool = True
    demo_widget_keys: dict = field(default_factory=dict)   # tenant -> (key_id, private key b64); demo host app only
    default_daily_limit: int = 20


class Caller(BaseModel):
    tenant: str
    role: str
    via: str                 # rest | console
    who: str                 # key:<hash prefix> | email


class DisputeIn(BaseModel):
    model_config = ConfigDict(extra="allow")          # unknown fields are dropped after being logged
    customer_id: str = Field(min_length=1, max_length=64)
    invoice_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)
    subject: str = Field(default="Billing dispute", min_length=1, max_length=200)
    channel: str | None = Field(default=None, pattern="^(rest|console|email)$")


class WidgetDisputeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invoice_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)
    subject: str = Field(default="Question about my invoice", min_length=1, max_length=200)


class ApprovalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approve: bool
    expected_amount_minor: int = Field(ge=1)
    expected_decision_hash: str = Field(pattern="^[0-9a-f]{64}$")


class WebhookIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(pattern="^https://", max_length=500)
    events: list[str] = Field(min_length=1)


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=200)


def create_app(store, sources: dict, settings: Settings, decisions=None, runner=None, approvals=None,
               hub=None, slack_http: httpx.Client | None = None) -> FastAPI:
    app = FastAPI(title="Billing Dispute API", version="1.0.0", docs_url=None, redoc_url=None,
                  openapi_url="/v1/openapi.json")
    slack_http = slack_http or httpx.Client(timeout=10)

    def not_found(what: str):
        # Same answer whether the object is another tenant's or does not exist: no existence oracle.
        return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")

    # ------------------------------------------------------------ credentials
    def caller(request: Request) -> Caller:
        authz = request.headers.get("authorization", "")
        if authz:
            if not authz.lower().startswith("bearer ") or len(authz) < 20:
                _audit("auth_failed", reason="malformed", path=request.url.path)
                raise HTTPException(401, "missing or malformed credential", headers={"WWW-Authenticate": "Bearer"})
            h = hashlib.sha256(authz[7:].strip().encode()).hexdigest()
            r = store.resolve_api_key(h)
            if not r:
                _audit("auth_failed", reason="unknown_or_suspended", key=h[:12], path=request.url.path)
                raise HTTPException(401, "invalid credential", headers={"WWW-Authenticate": "Bearer"})
            return Caller(tenant=r["tenant_id"], role=r["role"], via="rest", who=f"key:{h[:12]}")
        sess = auth.read_session(settings.server_secret, request.cookies.get(COOKIE))
        if sess:
            if request.method not in ("GET", "HEAD") and request.headers.get("x-bda-console") != "1":
                raise HTTPException(403, "console requests must come from the console")      # CSRF guard
            return Caller(tenant=sess["t"], role=sess["r"], via="console", who=sess["e"])
        _audit("auth_failed", reason="missing", path=request.url.path)
        raise HTTPException(401, "missing or malformed credential", headers={"WWW-Authenticate": "Bearer"})

    def approver(c: Caller = Depends(caller)) -> Caller:
        if c.role != "approver":
            _audit("forbidden", tenant=c.tenant, role=c.role, who=c.who)
            raise HTTPException(403, "approver role required")
        return c

    def customer(request: Request) -> dict:
        tok = request.headers.get("authorization", "")[7:].strip() if \
            request.headers.get("authorization", "").lower().startswith("bearer ") else ""
        kid = auth.widget_key_id(tok) if tok else None
        k = store.lookup("resolve_widget_key", kid) if kid else None
        data = auth.verify_widget_token(k["public_key"], tok) if k else None
        if not data:
            _audit("auth_failed", reason="widget_token", path=request.url.path)
            raise HTTPException(401, "invalid or expired widget token")
        return {"tenant": k["tenant_id"], "customer": data["sub"]}

    # ------------------------------------------------------------ shared
    def _limit(tenant: str) -> int:
        r = store.one(tenant, "SELECT daily_dispute_limit FROM tenant_settings WHERE tenant_id=?", tenant)
        return r["daily_dispute_limit"] if r else settings.default_daily_limit

    def _file(tenant: str, customer_id: str, invoice_id: str, message: str, subject: str, channel: str, who: str):
        src = sources.get(tenant)
        try:
            inv = src.invoice(invoice_id)
            src.customer(customer_id)
        except NotFound:
            _audit("dispute_rejected", tenant=tenant, reason="invoice_or_customer_not_found", who=who)
            raise not_found("invoice or customer")
        if inv["customer"] != customer_id:
            raise not_found("invoice or customer")
        since = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        n = store.one(tenant, "SELECT count(*) AS n FROM disputes WHERE tenant_id=? AND created_at >= ?", tenant, since)
        if n["n"] >= _limit(tenant):
            _audit("rate_limited", tenant=tenant, who=who)
            raise HTTPException(429, "daily dispute limit reached for this tenant")
        did = "dsp_" + uuid.uuid4().hex[:16]
        rec = {"dispute_id": did, "tenant": tenant, "customer": customer_id, "invoice": invoice_id,
               "message": message, "subject": subject, "filed_at": date.today().isoformat(), "channel": channel}
        with store.tx(tenant) as db:
            db.execute("INSERT INTO disputes (dispute_id, tenant_id, customer_id, invoice_id, message, filed_at, "
                       "channel, status, created_at, subject) VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (did, tenant, customer_id, invoice_id, message, rec["filed_at"], channel, "received", now(),
                        subject))
        _audit("dispute_filed", tenant=tenant, dispute=did, channel=channel, who=who)
        if hub:
            hub.emit(tenant, did, "dispute.filed", {"channel": channel, "invoice_id": invoice_id,
                                                    "customer_id": customer_id, "filed_by": who})
        if runner:
            runner.submit(tenant, rec)
        return {"dispute_id": did, "status": "received"}

    def _detail(tenant: str, dispute_id: str, staff: bool) -> dict:
        d = store.one(tenant, "SELECT dispute_id, customer_id, invoice_id, subject, message, filed_at, channel, status, "
                      "created_at FROM disputes WHERE tenant_id=? AND dispute_id=?", tenant, dispute_id)
        dec = store.one(tenant, "SELECT decision, root_cause, subtype, credit_minor, route, status, decision_hash "
                        "FROM decisions WHERE tenant_id=? AND dispute_id=?", tenant, dispute_id)
        if not d and not dec:
            raise not_found("dispute")
        out = {"dispute": d, "decision": dec}
        fu = store.one(tenant, "SELECT detail FROM dispute_events WHERE tenant_id=? AND dispute_id=? AND kind IN "
                       "('approval.decided','customer.followup') ORDER BY event_id DESC LIMIT 1", tenant, dispute_id)
        fu_detail = ((json.loads(fu["detail"]) if isinstance(fu["detail"], str) else fu["detail"]) if fu else {}) or {}
        followup = fu_detail.get("customer_followup") or fu_detail.get("text")
        if d:
            r = store.one(tenant, "SELECT session_id, stop_reason, resolution, customer_reply, internal_note, validator, "
                          "decision_action, grader, cost_cents, elapsed_s, tokens FROM dispute_results WHERE tenant_id=? "
                          "AND dispute_id=?", tenant, dispute_id)
            if staff:
                out["result"] = r
                out["events"] = store.all(tenant, "SELECT kind, detail, at FROM dispute_events WHERE tenant_id=? AND "
                                          "dispute_id=? ORDER BY event_id", tenant, dispute_id)
                out["links"] = store.all(tenant, "SELECT system, external_id, detail FROM external_links WHERE "
                                         "tenant_id=? AND dispute_id=?", tenant, dispute_id)
                out["followup"] = followup
                out["approval"] = store.one(tenant, "SELECT approval_id, credit_minor, reason, status, decided_by, "
                                            "decided_at, decision_hash FROM approvals WHERE tenant_id=? AND dispute_id=? "
                                            "ORDER BY created_at DESC LIMIT 1", tenant, dispute_id)
            else:   # the customer sees status and the reply written for them; nothing internal
                out = {"dispute": {k: d[k] for k in ("dispute_id", "invoice_id", "subject", "status", "created_at")},
                       "reply": (r or {}).get("customer_reply"), "followup": followup,
                       "outcome": ({"decision": dec["decision"], "credit_minor": dec["credit_minor"],
                                    "status": dec["status"]} if dec else None)}
        return out

    # ------------------------------------------------------------ REST + console
    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    @app.get("/v1/me")
    def me(c: Caller = Depends(caller)):
        return {"tenant": c.tenant, "role": c.role, "via": c.via, "who": c.who}

    @app.post("/v1/disputes", status_code=201)
    def file_dispute(body: DisputeIn, c: Caller = Depends(caller)):
        extra = sorted((body.model_extra or {}).keys())
        if extra:
            _audit("ignored_fields", tenant=c.tenant, fields=extra, who=c.who)
        channel = "console" if c.via == "console" else (body.channel or "rest")
        return _file(c.tenant, body.customer_id, body.invoice_id, body.message, body.subject, channel, c.who)

    @app.get("/v1/disputes")
    def list_disputes(c: Caller = Depends(caller), limit: int = 50):
        rows = store.all(c.tenant, "SELECT d.dispute_id, d.customer_id, d.invoice_id, d.subject, d.channel, d.status, "
                         "d.created_at, x.decision, x.credit_minor, x.route, x.status AS decision_status, x.root_cause "
                         "FROM disputes d LEFT JOIN decisions x ON x.tenant_id=d.tenant_id AND x.dispute_id=d.dispute_id "
                         "WHERE d.tenant_id=? ORDER BY d.created_at DESC LIMIT ?", c.tenant, max(1, min(limit, 200)))
        return {"disputes": rows}

    @app.get("/v1/disputes/{dispute_id}")
    def get_dispute(dispute_id: str, c: Caller = Depends(caller)):
        return _detail(c.tenant, dispute_id, staff=True)

    @app.get("/v1/customers/{customer_id}/invoices")
    def customer_invoices(customer_id: str, c: Caller = Depends(caller)):
        try:
            sources[c.tenant].customer(customer_id)
        except NotFound:
            raise not_found("customer")
        return {"invoices": _invoices(c.tenant, customer_id)}

    @app.get("/v1/customers")
    def customers(c: Caller = Depends(caller)):
        return {"customers": [{"id": x["id"], "name": x.get("name")} for x in sources[c.tenant].customers()]}

    def _invoices(tenant, customer_id):
        return [{"id": i["id"], "number": i.get("number"), "date": i.get("created"), "total_minor": i.get("total"),
                 "status": i.get("status")} for i in sources[tenant].invoices_for(customer_id)]

    @app.get("/v1/approvals")
    def list_approvals(c: Caller = Depends(approver)):
        rows = store.all(c.tenant, "SELECT a.approval_id, a.dispute_id, a.credit_minor, a.reason, a.decision_hash, "
                         "a.created_at, d.invoice_id, d.root_cause, d.subtype FROM approvals a JOIN decisions d "
                         "ON d.tenant_id=a.tenant_id AND d.dispute_id=a.dispute_id "
                         "WHERE a.tenant_id=? AND a.status='pending' ORDER BY a.created_at", c.tenant)
        return {"approvals": rows}

    @app.post("/v1/approvals/{approval_id}")
    def decide(approval_id: str, body: ApprovalIn, c: Caller = Depends(approver)):
        if approvals is None:
            raise HTTPException(503, "decision service not configured")
        try:
            res = approvals.decide(c.tenant, approval_id, body.approve, c.who, body.expected_amount_minor,
                                   body.expected_decision_hash, via=c.via)
        except PolicyViolation as e:
            if "not found" in str(e):
                raise not_found("approval")
            _audit("approval_refused", tenant=c.tenant, approval=approval_id, reason=str(e))
            raise HTTPException(409, str(e))
        _audit("approval_decided", tenant=c.tenant, approval=approval_id, status=res["status"], who=c.who)
        return res

    @app.post("/v1/webhooks", status_code=201)
    def add_webhook(body: WebhookIn, c: Caller = Depends(approver)):
        bad = [e for e in body.events if e not in EVENTS]
        if bad:
            raise HTTPException(422, f"unknown events: {bad}")
        eid, secret = "whe_" + uuid.uuid4().hex[:16], new_secret()
        with store.tx(c.tenant) as db:
            db.execute("INSERT INTO webhook_endpoints (endpoint_id, tenant_id, url, secret, events) VALUES (?,?,?,?,?)",
                       (eid, c.tenant, body.url, secret, json.dumps(sorted(set(body.events)))))
        _audit("webhook_added", tenant=c.tenant, endpoint=eid, who=c.who)
        return {"endpoint_id": eid, "url": body.url, "events": sorted(set(body.events)), "secret": secret,
                "note": "The secret is shown once. Verify X-BDA-Signature with it."}

    @app.get("/v1/webhooks")
    def list_webhooks(c: Caller = Depends(approver)):
        return {"endpoints": store.all(c.tenant, "SELECT endpoint_id, url, events, active, created_at FROM "
                                       "webhook_endpoints WHERE tenant_id=? ORDER BY created_at", c.tenant)}

    @app.post("/v1/webhooks/{endpoint_id}/disable")
    def disable_webhook(endpoint_id: str, c: Caller = Depends(approver)):
        with store.tx(c.tenant) as db:
            n = db.execute("UPDATE webhook_endpoints SET active=false WHERE tenant_id=? AND endpoint_id=?",
                           (c.tenant, endpoint_id)).rowcount
        if not n:
            raise not_found("webhook endpoint")
        return {"endpoint_id": endpoint_id, "active": False}

    @app.get("/v1/webhooks/deliveries")
    def deliveries(c: Caller = Depends(approver), limit: int = 50):
        return {"deliveries": store.all(c.tenant, "SELECT delivery_id, endpoint_id, event, dispute_id, attempts, "
                                        "status_code, delivered, last_error, created_at FROM webhook_deliveries WHERE "
                                        "tenant_id=? ORDER BY created_at DESC LIMIT ?", c.tenant, max(1, min(limit, 200)))}

    # ------------------------------------------------------------ console session
    @app.post("/console/login")
    def login(body: LoginIn, response: Response):
        u = store.lookup("resolve_console_user", body.email.strip().lower())
        if not auth.check_password(body.password, u["password_hash"] if u else None):
            _audit("console_login_failed", email_hash=hashlib.sha256(body.email.lower().encode()).hexdigest()[:12])
            raise HTTPException(401, "wrong email or password")
        tok = auth.issue_session(settings.server_secret, u["tenant_id"], u["role"], body.email.strip().lower(),
                                 u["display_name"])
        response.set_cookie(COOKIE, tok, max_age=auth.SESSION_TTL_S, httponly=True, secure=settings.secure_cookies,
                            samesite="strict", path="/")
        _audit("console_login", tenant=u["tenant_id"], email=body.email.strip().lower())
        return {"tenant": u["tenant_id"], "role": u["role"], "name": u["display_name"]}

    @app.post("/console/logout")
    def logout(response: Response):
        response.delete_cookie(COOKIE, path="/")
        return {"ok": True}

    @app.get("/console/session")
    def session_info(request: Request):
        s = auth.read_session(settings.server_secret, request.cookies.get(COOKIE))
        if not s:
            raise HTTPException(401, "not signed in")
        return {"tenant": s["t"], "role": s["r"], "email": s["e"], "name": s["n"]}

    # ------------------------------------------------------------ widget
    @app.get("/v1/widget/invoices")
    def w_invoices(cu: dict = Depends(customer)):
        return {"invoices": _invoices(cu["tenant"], cu["customer"])}

    @app.post("/v1/widget/disputes", status_code=201)
    def w_file(body: WidgetDisputeIn, cu: dict = Depends(customer)):
        return _file(cu["tenant"], cu["customer"], body.invoice_id, body.message, body.subject, "widget",
                     f"customer:{cu['customer']}")

    @app.get("/v1/widget/disputes")
    def w_list(cu: dict = Depends(customer)):
        rows = store.all(cu["tenant"], "SELECT dispute_id, invoice_id, subject, status, created_at FROM disputes WHERE "
                         "tenant_id=? AND customer_id=? ORDER BY created_at DESC LIMIT 20", cu["tenant"], cu["customer"])
        return {"disputes": rows}

    @app.get("/v1/widget/disputes/{dispute_id}")
    def w_get(dispute_id: str, cu: dict = Depends(customer)):
        d = store.one(cu["tenant"], "SELECT customer_id FROM disputes WHERE tenant_id=? AND dispute_id=?",
                      cu["tenant"], dispute_id)
        if not d or d["customer_id"] != cu["customer"]:
            raise not_found("dispute")
        return _detail(cu["tenant"], dispute_id, staff=False)

    # ------------------------------------------------------------ Slack
    @app.post("/slack/interactions")
    async def slack_interactions(request: Request):
        raw = await request.body()
        if not settings.slack_signing_secret or not slack_mod.verify_signature(
                settings.slack_signing_secret, request.headers.get("x-slack-request-timestamp", ""), raw,
                request.headers.get("x-slack-signature", "")):
            _audit("slack_signature_rejected")
            raise HTTPException(401, "bad signature")
        payload = json.loads(urllib.parse.parse_qs(raw.decode()).get("payload", ["{}"])[0])
        if payload.get("type") != "block_actions" or not payload.get("actions"):
            return Response(status_code=200)
        act = payload["actions"][0]
        channel = (payload.get("channel") or {}).get("id") or (payload.get("container") or {}).get("channel_id")
        ts = (payload.get("container") or {}).get("message_ts") or (payload.get("message") or {}).get("ts")
        user = (payload.get("user") or {}).get("id")
        threading.Thread(target=_slack_decide, args=(channel, ts, user, act, payload.get("response_url")),
                         daemon=True).start()
        return Response(status_code=200)             # Slack expects an answer within 3 seconds

    def _slack_reply(response_url, text):
        if response_url and response_url.startswith("https://hooks.slack.com/"):
            try:
                slack_http.post(response_url, json={"response_type": "ephemeral", "replace_original": False,
                                                    "text": text})
            except httpx.HTTPError:
                log.warning("slack response_url failed")

    def _slack_decide(channel, ts, user, act, response_url):
        m = store.lookup("resolve_slack_message", channel, ts) if channel and ts else None
        if not m or act.get("value") != m["approval_id"] or act.get("action_id") not in ("approve", "reject"):
            _audit("slack_action_rejected", reason="unknown_message", channel=channel)
            return _slack_reply(response_url, "This approval card is not recognised.")
        tenant = m["tenant_id"]
        ok = store.one(tenant, "SELECT display_name FROM slack_approvers WHERE tenant_id=? AND slack_user_id=?",
                       tenant, user)
        if not ok:
            _audit("slack_action_rejected", reason="not_an_approver", tenant=tenant, slack_user=user)
            return _slack_reply(response_url, "You are not an approver for this tenant. Nothing was changed.")
        a = approvals.pending(tenant, m["approval_id"]) if approvals else None
        if not a or a["status"] != "pending":
            return _slack_reply(response_url, f"This approval is already {a['status'] if a else 'closed'}.")
        try:
            approvals.decide(tenant, a["approval_id"], act["action_id"] == "approve", f"slack:{ok['display_name']}",
                             a["credit_minor"], a["decision_hash"], via="slack", slack_user=user)
            _audit("approval_decided", tenant=tenant, approval=a["approval_id"], via="slack", slack_user=user)
        except PolicyViolation as e:
            _slack_reply(response_url, f"Not applied: {e}")

    # ------------------------------------------------------------ pages
    def _frame_policy(tenant: str | None) -> str:
        origins = ["'self'"]
        if tenant and tenant in sources:
            r = store.one(tenant, "SELECT widget_origins FROM tenant_settings WHERE tenant_id=?", tenant)
            if r and r["widget_origins"]:
                origins += [o for o in r["widget_origins"] if o.startswith("https://")]
        return "frame-ancestors " + " ".join(origins)

    @app.get("/widget/")
    def widget_page(tenant: str | None = None):
        # `tenant` only selects which origins may frame the page; it grants nothing (the token does).
        return FileResponse(WEB / "widget" / "index.html",
                            headers={"Content-Security-Policy": _frame_policy(tenant), "Cache-Control": "no-store"})

    @app.get("/widget/embed.js")
    def widget_embed():
        return FileResponse(WEB / "widget" / "embed.js", media_type="application/javascript")

    @app.get("/demo/{tenant}")
    def demo_host(tenant: str):
        if tenant not in settings.demo_widget_keys:
            raise not_found("page")
        name, plan, accent = DEMO_BRANDS.get(tenant, (tenant, "", "#3a4fb8"))
        html = ((WEB / "demo" / "host.html").read_text().replace("{{TENANT}}", tenant).replace("{{NAME}}", name)
                .replace("{{PLAN}}", plan).replace("{{ACCENT}}", accent))
        return HTMLResponse(html, headers={"Content-Security-Policy": "frame-ancestors 'none'"})

    @app.post("/demo/{tenant}/token")
    def demo_token(tenant: str, body: dict):
        """Stands in for the tenant's own backend in the demo host app: signs a customer token with the
        tenant's private key. A real tenant runs this in their backend, for their logged-in customer."""
        if tenant not in settings.demo_widget_keys:
            raise not_found("page")
        cust = str(body.get("customer_id", ""))
        try:
            sources[tenant].customer(cust)
        except NotFound:
            raise not_found("customer")
        kid, priv = settings.demo_widget_keys[tenant]
        return {"token": auth.sign_widget_token(priv, kid, cust, ttl_s=600)}

    @app.get("/demo/{tenant}/customers")
    def demo_customers(tenant: str):
        if tenant not in settings.demo_widget_keys:
            raise not_found("page")
        rows = [{"id": x["id"], "name": x.get("name")} for x in sources[tenant].customers()]
        return {"customers": sorted(rows, key=lambda r: (r["name"] or r["id"]).lower())}

    @app.get("/")
    def root():
        return RedirectResponse("/console/")

    if (WEB / "console" / "dist").exists():
        app.mount("/console", StaticFiles(directory=WEB / "console" / "dist", html=True), name="console")

    @app.exception_handler(Exception)
    def unhandled(request: Request, exc: Exception):     # never leak internals (or another tenant's data) in errors
        log.exception("unhandled error on %s", request.url.path)
        return JSONResponse({"detail": "internal error"}, status_code=500)

    return app

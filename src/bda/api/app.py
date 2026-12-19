"""Dispute API: the one entry point for callers (console, widget, REST, Slack) — Tenancy invariant T1.

The tenant comes only from the caller's API key (SHA-256 looked up through the store), never from the request.
A tenant field sent in a body is ignored and logged. Every read and write goes through the store with that tenant,
so on PostgreSQL row-level security applies underneath the API's own checks.

Roles: `caller` files and reads disputes; `approver` also lists and decides approvals.

    POST /v1/disputes              file a dispute (invoice must belong to the caller's tenant and customer)
    GET  /v1/disputes/{id}         the dispute and, once decided, its decision
    GET  /v1/approvals             pending approvals (approver)
    POST /v1/approvals/{id}        approve or reject the exact amount and decision shown (approver)

Running the agents for a filed dispute is the job runner's concern (orchestrator); the API records the dispute and
hands it to the runner passed in at construction.
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import date
from typing import Callable

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from bda.decisions.service import DecisionService, PolicyViolation
from bda.decisions.store import now
from bda.engine import NotFound

log = logging.getLogger("bda.api")


def _audit(event: str, **kw) -> None:
    log.info(json.dumps({"event": event, **kw}, sort_keys=True))


class Caller(BaseModel):
    tenant: str
    role: str
    key_hash_prefix: str


class DisputeIn(BaseModel):
    model_config = ConfigDict(extra="allow")          # unknown fields are dropped after being logged
    customer_id: str = Field(min_length=1, max_length=64)
    invoice_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)
    channel: str = Field(default="rest", pattern="^(rest|console|widget|slack|email)$")


class ApprovalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approve: bool
    expected_amount_minor: int = Field(ge=1)
    expected_decision_hash: str = Field(pattern="^[0-9a-f]{64}$")


def create_app(store, sources: dict, decisions: DecisionService | None = None,
               runner: Callable[[str, dict], None] | None = None) -> FastAPI:
    app = FastAPI(title="Billing Dispute API", version="1.0.0", docs_url=None, redoc_url=None, openapi_url=None)

    def caller(request: Request) -> Caller:
        auth = request.headers.get("authorization", "")
        if not auth.lower().startswith("bearer ") or len(auth) < 20:
            _audit("auth_failed", reason="missing", path=request.url.path)
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing or malformed credential",
                                headers={"WWW-Authenticate": "Bearer"})
        h = hashlib.sha256(auth[7:].strip().encode()).hexdigest()
        r = store.resolve_api_key(h)
        if not r:
            _audit("auth_failed", reason="unknown_or_suspended", key=h[:12], path=request.url.path)
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid credential", headers={"WWW-Authenticate": "Bearer"})
        return Caller(tenant=r["tenant_id"], role=r["role"], key_hash_prefix=h[:12])

    def approver(c: Caller = Depends(caller)) -> Caller:
        if c.role != "approver":
            _audit("forbidden", tenant=c.tenant, role=c.role, key=c.key_hash_prefix)
            raise HTTPException(status.HTTP_403_FORBIDDEN, "approver role required")
        return c

    def not_found(what: str):
        # Same answer whether the object is another tenant's or does not exist: no existence oracle.
        return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")

    @app.post("/v1/disputes", status_code=201)
    def file_dispute(body: DisputeIn, c: Caller = Depends(caller)):
        extra = sorted((body.model_extra or {}).keys())
        if extra:
            _audit("ignored_fields", tenant=c.tenant, fields=extra, key=c.key_hash_prefix)
        src = sources.get(c.tenant)
        try:
            inv = src.invoice(body.invoice_id)
            src.customer(body.customer_id)
        except NotFound:
            _audit("dispute_rejected", tenant=c.tenant, reason="invoice_or_customer_not_found")
            raise not_found("invoice or customer")
        if inv["customer"] != body.customer_id:
            raise not_found("invoice or customer")
        did = "dsp_" + uuid.uuid4().hex[:16]
        rec = {"dispute_id": did, "tenant": c.tenant, "customer": body.customer_id, "invoice": body.invoice_id,
               "message": body.message, "filed_at": date.today().isoformat(), "channel": body.channel}
        with store.tx(c.tenant) as db:
            db.execute("INSERT INTO disputes VALUES (?,?,?,?,?,?,?,?,?)",
                       (did, c.tenant, body.customer_id, body.invoice_id, body.message, rec["filed_at"],
                        body.channel, "received", now()))
        _audit("dispute_filed", tenant=c.tenant, dispute=did, channel=body.channel)
        if runner:
            runner(c.tenant, rec)
        return {"dispute_id": did, "status": "received"}

    @app.get("/v1/disputes/{dispute_id}")
    def get_dispute(dispute_id: str, c: Caller = Depends(caller)):
        d = store.one(c.tenant, "SELECT dispute_id, customer_id, invoice_id, filed_at, channel, status, created_at "
                      "FROM disputes WHERE tenant_id=? AND dispute_id=?", c.tenant, dispute_id)
        dec = store.one(c.tenant, "SELECT decision, root_cause, subtype, credit_minor, route, status, decision_hash "
                        "FROM decisions WHERE tenant_id=? AND dispute_id=?", c.tenant, dispute_id)
        if not d and not dec:
            _audit("not_found", tenant=c.tenant, dispute=dispute_id)
            raise not_found("dispute")
        return {"dispute": d, "decision": dec}

    @app.get("/v1/approvals")
    def list_approvals(c: Caller = Depends(approver)):
        rows = store.all(c.tenant, "SELECT a.approval_id, a.dispute_id, a.credit_minor, a.reason, a.decision_hash, "
                         "a.created_at, d.invoice_id, d.root_cause, d.subtype FROM approvals a JOIN decisions d "
                         "ON d.tenant_id=a.tenant_id AND d.dispute_id=a.dispute_id "
                         "WHERE a.tenant_id=? AND a.status='pending' ORDER BY a.created_at", c.tenant)
        return {"approvals": rows}

    @app.post("/v1/approvals/{approval_id}")
    def decide(approval_id: str, body: ApprovalIn, c: Caller = Depends(approver)):
        if decisions is None:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "decision service not configured")
        try:
            res = decisions.decide_approval(c.tenant, approval_id, body.approve, f"key:{c.key_hash_prefix}",
                                            body.expected_amount_minor, body.expected_decision_hash)
        except PolicyViolation as e:
            if "not found" in str(e):
                raise not_found("approval")
            _audit("approval_refused", tenant=c.tenant, approval=approval_id, reason=str(e))
            raise HTTPException(status.HTTP_409_CONFLICT, str(e))
        _audit("approval_decided", tenant=c.tenant, approval=approval_id, status=res["status"])
        return res

    @app.exception_handler(Exception)
    def unhandled(request: Request, exc: Exception):     # never leak internals (or another tenant's data) in errors
        log.exception("unhandled error on %s", request.url.path)
        return JSONResponse({"detail": "internal error"}, status_code=500)

    return app

"""Outbound webhooks for REST integrations.

Each tenant registers HTTPS endpoints and the events it wants. Every delivery is a JSON POST signed with the
endpoint's own secret, so a receiver can verify it came from us and was not replayed:

    X-BDA-Event:      dispute.decided
    X-BDA-Delivery:   whd_...                       (unique; receivers de-duplicate on it)
    X-BDA-Signature:  t=<unix seconds>,v1=<hex HMAC-SHA256(secret, "<t>.<raw body>")>

Receivers should reject a signature older than five minutes. Deliveries are retried (3 attempts, backoff) and
every attempt is recorded in webhook_deliveries.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import time
import uuid

import httpx

log = logging.getLogger("bda.webhooks")

EVENTS = ("dispute.filed", "dispute.decided", "dispute.failed", "approval.requested", "approval.decided",
          "credit.issued")
TOLERANCE_S = 300


def new_secret() -> str:
    return "whsec_" + secrets.token_urlsafe(32)


def sign(secret: str, body: bytes, ts: int | None = None) -> str:
    ts = int(time.time()) if ts is None else ts
    mac = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


def verify(secret: str, body: bytes, header: str, now: int | None = None) -> bool:
    """Receiver-side check (also used by tests and by the documentation example)."""
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        ts = int(parts["t"])
    except (ValueError, KeyError):
        return False
    now = int(time.time()) if now is None else now
    if abs(now - ts) > TOLERANCE_S:
        return False
    expected = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, parts.get("v1", ""))


class WebhookSender:
    def __init__(self, store, http: httpx.Client | None = None, attempts: int = 3, backoff_s: float = 2.0):
        self.store, self.http = store, http or httpx.Client(timeout=10)
        self.attempts, self.backoff_s = attempts, backoff_s

    def endpoints_for(self, tenant: str, event: str) -> list[dict]:
        rows = self.store.all(tenant, "SELECT endpoint_id, url, secret, events FROM webhook_endpoints "
                              "WHERE tenant_id=? AND active", tenant)
        return [r for r in rows if event in (r["events"] if isinstance(r["events"], list) else json.loads(r["events"]))]

    def send(self, tenant: str, event: str, data: dict, dispute_id: str | None = None) -> list[dict]:
        out = []
        for ep in self.endpoints_for(tenant, event):
            did = "whd_" + uuid.uuid4().hex[:20]
            body = json.dumps({"id": did, "event": event, "tenant": tenant, "created": int(time.time()),
                               "data": data}, separators=(",", ":"), sort_keys=True).encode()
            with self.store.tx(tenant) as db:
                db.execute("INSERT INTO webhook_deliveries (delivery_id, tenant_id, endpoint_id, event, dispute_id) "
                           "VALUES (?,?,?,?,?)", (did, tenant, ep["endpoint_id"], event, dispute_id))
            status, err, ok = None, None, False
            for attempt in range(1, self.attempts + 1):
                try:
                    r = self.http.post(ep["url"], content=body, headers={
                        "Content-Type": "application/json", "User-Agent": "bda-webhooks/1.0",
                        "X-BDA-Event": event, "X-BDA-Delivery": did, "X-BDA-Signature": sign(ep["secret"], body)})
                    status, ok, err = r.status_code, 200 <= r.status_code < 300, None if r.is_success else r.text[:300]
                except httpx.HTTPError as e:
                    status, ok, err = None, False, repr(e)[:300]
                with self.store.tx(tenant) as db:
                    db.execute("UPDATE webhook_deliveries SET attempts=?, status_code=?, delivered=?, last_error=?, "
                               "updated_at=now() WHERE tenant_id=? AND delivery_id=?",
                               (attempt, status, ok, err, tenant, did))
                if ok or (status is not None and 400 <= status < 500 and status not in (408, 429)):
                    break                                   # success, or a client error that a retry cannot fix
                time.sleep(self.backoff_s * attempt)
            log.info(json.dumps({"event": "webhook_delivery", "tenant": tenant, "endpoint": ep["endpoint_id"],
                                 "webhook_event": event, "delivered": ok, "status": status}))
            out.append({"delivery_id": did, "endpoint_id": ep["endpoint_id"], "delivered": ok, "status": status})
        return out

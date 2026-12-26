"""Decision service: route a validated decision, hold approvals, issue credits, detect repeats.

Money moves only here, in code, after the deterministic validator has passed.
  - The credit amount and remedy come from the billing engine, not from the agent's text.
  - Within the limit and refund window: issued at once with an idempotency key.
  - Otherwise: an approval request bound to the amount and a hash of the decision. Approving
    issues exactly that decision; a changed decision needs a new approval.
  - Total credit on an invoice can never exceed what was collected for it.
"""
from __future__ import annotations

import hashlib
import json
import functools
import uuid
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Protocol

from bda.engine import diagnose_invoice, evaluate_credit

from .store import SQLiteStore, PgStore, dumps, now

DATA = Path(__file__).resolve().parents[3] / "data" / "synthetic"


class CreditWriter(Protocol):
    def credit_note(self, invoice_id: str, amount_minor: int, memo: str, idempotency_key: str) -> str: ...
    def refund(self, charge_id: str, amount_minor: int, memo: str, idempotency_key: str) -> str: ...


class DryRunWriter:
    """Records what would be issued; used for the JSON source and in tests."""

    def __init__(self):
        self.calls: list[dict] = []

    def find_existing(self, dispute_prefix, invoice_id, charge_id):
        if charge_id is not None and not str(charge_id).startswith(("ch_", "py_")):
            # Stripe answers "No such charge" for anything else (e.g. an invoice id); fail the same way here
            raise ValueError(f"No such charge: {charge_id!r}")
        for c in self.calls:
            if c["key"].startswith(dispute_prefix):
                return c["id"]
        return None

    def credited_on_invoice(self, tenant, invoice_id):
        return sum(c["amount"] for c in self.calls if c["invoice"] == invoice_id)

    def credit_note(self, invoice_id, amount_minor, memo, idempotency_key, dispute_id=None):
        ext = f"cn_dryrun_{idempotency_key[-12:]}"
        self.calls.append({"kind": "credit_note", "invoice": invoice_id, "amount": amount_minor,
                           "key": idempotency_key, "id": ext})
        return ext

    def refund(self, charge_id, amount_minor, memo, idempotency_key, dispute_id=None, invoice_id=None):
        ext = f"re_dryrun_{idempotency_key[-12:]}"
        self.calls.append({"kind": "refund", "charge": charge_id, "invoice": invoice_id, "amount": amount_minor,
                           "key": idempotency_key, "id": ext})
        return ext


def _serialised(fn):
    """Hold the store lock for a whole money operation: cap check, record and issue cannot interleave
    with another worker thread (found by the first parallel Stripe run, Build Log 39)."""
    @functools.wraps(fn)
    def wrapper(self, *a, **kw):
        with self.store.lock:
            return fn(self, *a, **kw)
    return wrapper


DECISION_COLS = ("dispute_id", "tenant_id", "invoice_id", "session_id", "filed_at", "decision", "root_cause", "subtype",
                 "signature", "credit_minor", "collected_minor", "remedy", "duplicate_charge", "decision_hash", "route",
                 "status", "validator", "created_at")
DECISION_UPSERT = (f"INSERT INTO decisions ({', '.join(DECISION_COLS)}) VALUES ({', '.join('?' * len(DECISION_COLS))}) "
                   "ON CONFLICT (tenant_id, dispute_id) DO UPDATE SET "
                   + ", ".join(f"{c}=excluded.{c}" for c in DECISION_COLS[2:]))
CREDIT_UPSERT = ("INSERT INTO credits (idempotency_key, tenant_id, dispute_id, invoice_id, kind, amount_minor, external_id, "
                 "status, created_at) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT (idempotency_key) DO UPDATE SET "
                 "external_id=excluded.external_id, status=excluded.status")


class PolicyViolation(Exception):
    pass


def decision_hash(dispute_id: str, invoice_id: str, credit_minor: int, remedy: str, target: str | None) -> str:
    return hashlib.sha256(dumps({"d": dispute_id, "i": invoice_id, "c": credit_minor, "r": remedy,
                                 "t": target}).encode()).hexdigest()


class DecisionService:
    def __init__(self, store: SQLiteStore | PgStore, writers: dict[str, CreditWriter],
                 limits: dict[str, int] | None = None):
        """`limits`: each tenant's approval limit from its policy (default: the policy file). The database guard on
        credits enforces them independently of this code; the store registers or verifies them here."""
        self.store, self.writers = store, writers
        if limits is None:
            from bda.engine import load_policies
            limits = {t: p["approval_limit_minor"] for t, p in load_policies(DATA).items() if t in writers}
        store.ensure_limits(limits)

    # -------------------------------------------------------------- record
    @_serialised
    def record(self, src, dispute: dict, resolution: dict, validator: dict, session_id: str | None) -> dict:
        """Persist a decision and act on it. Uses the engine's credit, never the agent's number."""
        tenant = src.tenant
        if dispute["tenant"] != tenant or dispute["invoice"] != resolution.get("invoice_id"):
            raise PolicyViolation("dispute, tenant and invoice do not match")
        dg = diagnose_invoice(src, dispute["invoice"])
        money = [f for f in dg["findings"] if f["credit_minor"] > 0]
        credit = dg["credit_candidate_minor"]
        top = max(money, key=lambda f: f["credit_minor"]) if money else None
        remedy = top["remedy"] if top else "none"
        target = (top.get("duplicate_charges") or [{}])[-1].get("id") if top and remedy == "refund_duplicate_payment" \
            else dispute["invoice"]
        dh = decision_hash(dispute["dispute_id"], dispute["invoice"], credit, remedy, target)
        pol = evaluate_credit(src, dispute["invoice"], credit, dispute["filed_at"])

        if not validator["pass"]:
            route, status = "blocked", "rejected_by_validator"
        elif credit == 0:
            route, status = "no_credit", "closed"
        elif self._credited_by_others(tenant, dispute["dispute_id"], dispute["invoice"],
                                      target if remedy == "refund_duplicate_payment" else None, credit) > 0:
            # The engine's credit is the invoice's whole overcharge. Anything this or another dispute already
            # credited on the invoice was part of it: never pay it twice (same error reported via two channels).
            route, status = "already_credited", "closed"
        elif pol["requires_approval"]:
            route, status = "approval", "awaiting_approval"
        else:
            route, status = "auto_credit", "approved"
        sig = None
        if top:
            sig = dumps({"root_cause": top["root_cause"], "subtype": top.get("subtype"),
                         "signature": top.get("signature")})
        with self.store.tx(tenant) as db:
            db.execute(DECISION_UPSERT, (
                dispute["dispute_id"], tenant, dispute["invoice"], session_id, dispute["filed_at"],
                resolution.get("decision"), top["root_cause"] if top else "none", top.get("subtype") if top else None,
                sig, credit, dg["collected_minor"], remedy, target if remedy == "refund_duplicate_payment" else None, dh, route, status,
                dumps(validator), now()))
        out = {"dispute_id": dispute["dispute_id"], "route": route, "status": status, "credit_minor": credit,
               "remedy": remedy, "decision_hash": dh, "approval_reason": pol["approval_reason"]}
        if route == "auto_credit":
            out["credit"] = self._issue(tenant, dispute["dispute_id"])
        elif route == "approval":
            out["approval_id"] = self._request_approval(tenant, dispute["dispute_id"], credit, dh, pol["approval_reason"])
        return out

    def _credited_by_others(self, tenant: str, dispute_id: str, invoice_id: str, charge_id: str | None,
                            own_amount: int) -> int:
        """Credited on the invoice by anything other than this dispute's own (replayable) credit."""
        own_store = self.store.one(tenant, "SELECT COALESCE(SUM(amount_minor),0) AS s FROM credits WHERE tenant_id=? "
                                   "AND dispute_id=? AND invoice_id=? AND status IN ('issued','pending')",
                                   tenant, dispute_id, invoice_id)["s"]
        own_money = 0
        w = self.writers[tenant]
        if w.find_existing(f"bda-{tenant}-{dispute_id}-", invoice_id, charge_id):
            own_money = max(int(own_store), own_amount)
        return max(self.store.credited_on_invoice(tenant, invoice_id) - int(own_store),
                   w.credited_on_invoice(tenant, invoice_id) - own_money)

    def _credited(self, tenant: str, invoice_id: str) -> int:
        """Credited on the invoice so far: this store and the money system, whichever knows more."""
        return max(self.store.credited_on_invoice(tenant, invoice_id),
                   self.writers[tenant].credited_on_invoice(tenant, invoice_id))

    # ----------------------------------------------------------- approvals
    def _request_approval(self, tenant, dispute_id, credit, dh, reason) -> str:
        existing = self.store.one(tenant, "SELECT approval_id FROM approvals WHERE tenant_id=? AND dispute_id=? AND "
                                  "decision_hash=? AND status='pending'", tenant, dispute_id, dh)
        if existing:
            return existing["approval_id"]
        aid = "apr_" + uuid.uuid4().hex[:16]
        with self.store.tx(tenant) as db:
            db.execute("INSERT INTO approvals VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (aid, tenant, dispute_id, credit, dh, reason, "pending", None, None, now()))
        return aid

    @_serialised
    def decide_approval(self, tenant: str, approval_id: str, approve: bool, by: str,
                        expected_amount_minor: int, expected_hash: str) -> dict:
        """The approver confirms the exact amount and decision they saw; anything else is refused."""
        a = self.store.one(tenant, "SELECT * FROM approvals WHERE tenant_id=? AND approval_id=?", tenant, approval_id)
        if not a:
            raise PolicyViolation("approval not found for this tenant")
        if a["status"] != "pending":
            raise PolicyViolation(f"approval already {a['status']}")
        if a["credit_minor"] != expected_amount_minor or a["decision_hash"] != expected_hash:
            raise PolicyViolation("approval does not match the decision shown to the approver")
        d = self.store.one(tenant, "SELECT decision_hash FROM decisions WHERE tenant_id=? AND dispute_id=?", tenant,
                           a["dispute_id"])
        if not d or d["decision_hash"] != a["decision_hash"]:
            raise PolicyViolation("decision changed since approval was requested")
        with self.store.tx(tenant) as db:
            db.execute("UPDATE approvals SET status=?, decided_by=?, decided_at=? WHERE tenant_id=? AND approval_id=?",
                       ("approved" if approve else "rejected", by, now(), tenant, approval_id))
            db.execute("UPDATE decisions SET status=? WHERE tenant_id=? AND dispute_id=?",
                       ("approved" if approve else "credit_rejected", tenant, a["dispute_id"]))
        return {"approval_id": approval_id, "status": "approved" if approve else "rejected",
                "credit": self._issue(tenant, a["dispute_id"]) if approve else None}

    # -------------------------------------------------------------- issue
    def _issue(self, tenant: str, dispute_id: str) -> dict:
        d = self.store.one(tenant, "SELECT * FROM decisions WHERE tenant_id=? AND dispute_id=?", tenant, dispute_id)
        key = f"bda-{tenant}-{dispute_id}-{d['decision_hash'][:16]}"
        done = self.store.one(tenant, "SELECT * FROM credits WHERE tenant_id=? AND idempotency_key=?", tenant, key)
        if done and done["status"] == "issued":        # retry after success: replay, never issue twice
            return {"idempotency_key": key, "external_id": done["external_id"], "status": "issued", "replayed": True}
        if d["status"] != "approved":
            raise PolicyViolation(f"decision is {d['status']}, not approved")
        w = self.writers[tenant]
        prefix = f"bda-{tenant}-{dispute_id}-"
        ext = w.find_existing(prefix, d["invoice_id"], d["duplicate_charge"])
        if ext:   # issued by an earlier run (Stripe is the record of truth; its idempotency keys last 24 h)
            with self.store.tx(tenant) as db:
                db.execute(CREDIT_UPSERT,
                           (key, tenant, dispute_id, d["invoice_id"], d["remedy"], d["credit_minor"], ext, "issued", now()))
                db.execute("UPDATE decisions SET status='credited' WHERE tenant_id=? AND dispute_id=?", (tenant, dispute_id))
            return {"idempotency_key": key, "external_id": ext, "status": "issued", "replayed": True}
        others = self._credited_by_others(tenant, dispute_id, d["invoice_id"], d["duplicate_charge"], d["credit_minor"])
        if others > 0:      # e.g. two disputes on one invoice both approved: the overcharge is paid once
            raise PolicyViolation(f"invoice {d['invoice_id']} already credited {others}; its overcharge is "
                                  f"{d['credit_minor']}")
        already = self._credited(tenant, d["invoice_id"])
        cap = d["collected_minor"]
        if already + d["credit_minor"] > cap:
            raise PolicyViolation(f"cumulative credit {already + d['credit_minor']} would exceed {cap} on {d['invoice_id']}")
        with self.store.tx(tenant) as db:
            db.execute(CREDIT_UPSERT,
                       (key, tenant, dispute_id, d["invoice_id"], d["remedy"], d["credit_minor"], None, "pending", now()))
        memo = f"Billing dispute {dispute_id}: {d['root_cause']}"
        ext = (w.refund(d["duplicate_charge"], d["credit_minor"], memo, key, dispute_id, d["invoice_id"])
               if d["remedy"] == "refund_duplicate_payment"
               else w.credit_note(d["invoice_id"], d["credit_minor"], memo, key, dispute_id))
        with self.store.tx(tenant) as db:
            db.execute("UPDATE credits SET external_id=?, status='issued' WHERE tenant_id=? AND idempotency_key=?",
                       (ext, tenant, key))
            db.execute("UPDATE decisions SET status='credited' WHERE tenant_id=? AND dispute_id=?", (tenant, dispute_id))
        return {"idempotency_key": key, "external_id": ext, "status": "issued", "replayed": False}

    # ------------------------------------------------------- repeated errors
    def detect_repeats(self, tenant: str, threshold: int = 3, window_days: int = 30) -> list[dict]:
        rows = self.store.all(tenant, "SELECT dispute_id, filed_at, signature FROM decisions WHERE tenant_id=? AND "
                              "signature IS NOT NULL AND status != 'rejected_by_validator' ORDER BY filed_at", tenant)
        groups = defaultdict(list)
        for r in rows:
            groups[r["signature"]].append(r)
        alerts = []
        for sig, rs in groups.items():
            best = []
            for i, r in enumerate(rs):                       # largest cluster inside a sliding window
                start = date.fromisoformat(r["filed_at"])
                win = [x for x in rs[i:] if date.fromisoformat(x["filed_at"]) <= start + timedelta(days=window_days)]
                if len(win) > len(best):
                    best = win
            if len(best) >= threshold:
                ids = sorted(x["dispute_id"] for x in best)
                aid = "alr_" + hashlib.sha256(f"{tenant}{sig}{ids}".encode()).hexdigest()[:16]
                alert = {"alert_id": aid, "tenant_id": tenant, "signature": json.loads(sig), "dispute_ids": ids,
                         "count": len(ids), "window": [best[0]["filed_at"], best[-1]["filed_at"]],
                         "notify": ["finance", "engineering"]}
                with self.store.tx(tenant) as db:
                    db.execute("INSERT INTO alerts VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT (alert_id) DO NOTHING",
                               (aid, tenant, sig, dumps(ids), len(ids), alert["window"][0], alert["window"][1],
                                dumps(alert["notify"]), now()))
                alerts.append(alert)
        return alerts

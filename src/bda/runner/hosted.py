"""Hosted dispute runner and event hub (Area 5).

A dispute filed through any front end (REST API, console, widget) becomes one agent session, run by the same
orchestrator code as the evaluation runs, with the same agents, vaults and memory stores. Every step is written
to the dispute's timeline, and public events fan out, in order, to the tenant's webhooks, its helpdesk and its
Slack approvals channel. Approvals decided anywhere (Slack, console, REST) go through one function.
"""
from __future__ import annotations

import json
import logging
import tempfile
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from bda.decisions.service import DecisionService, PolicyViolation

log = logging.getLogger("bda.runner")
PUBLIC = {"dispute.filed", "dispute.decided", "dispute.failed", "approval.requested", "approval.decided",
          "credit.issued", "customer.followup"}


class Hub:
    """Timeline + ordered fan-out. One worker thread keeps side effects in order per process
    (a ticket exists before its notes; an approval card before its outcome)."""

    def __init__(self, store, webhooks=None, helpdesk: Callable[[str], object] | None = None,
                 slack=None, slack_channel: Callable[[str], str | None] | None = None):
        self.store, self.webhooks, self.helpdesk = store, webhooks, helpdesk
        self.slack, self.slack_channel = slack, slack_channel
        self._q = ThreadPoolExecutor(max_workers=1, thread_name_prefix="hub")

    def emit(self, tenant: str, dispute_id: str, kind: str, detail: dict | None = None, wait: bool = False):
        detail = detail or {}
        with self.store.tx(tenant) as db:
            db.execute("INSERT INTO dispute_events (tenant_id, dispute_id, kind, detail) VALUES (?,?,?,?)",
                       (tenant, dispute_id, kind, json.dumps(detail, default=str)))
        if kind in PUBLIC:
            f = self._q.submit(self._fan_out, tenant, dispute_id, kind, detail)
            if wait:
                f.result()

    def flush(self):
        self._q.submit(lambda: None).result()

    # ---------------------------------------------------------------- side effects
    def _note(self, tenant, dispute_id, kind, detail):
        with self.store.tx(tenant) as db:
            db.execute("INSERT INTO dispute_events (tenant_id, dispute_id, kind, detail) VALUES (?,?,?,?)",
                       (tenant, dispute_id, kind, json.dumps(detail, default=str)))

    def _link(self, tenant, dispute_id, system):
        r = self.store.one(tenant, "SELECT external_id, detail FROM external_links WHERE tenant_id=? AND dispute_id=? "
                           "AND system=?", tenant, dispute_id, system)
        return r

    def _fan_out(self, tenant, dispute_id, kind, detail):
        for name, fn in (("webhooks", self._to_webhooks), ("helpdesk", self._to_helpdesk), ("slack", self._to_slack)):
            try:
                fn(tenant, dispute_id, kind, detail)
            except Exception as e:      # one sink failing never blocks the others; the failure is on the timeline
                log.error("sink %s failed for %s %s: %s", name, dispute_id, kind, traceback.format_exc(limit=3))
                self._note(tenant, dispute_id, f"{name}.error", {"event": kind, "error": repr(e)[:300]})

    def _to_webhooks(self, tenant, dispute_id, kind, detail):
        if not self.webhooks:
            return
        sent = self.webhooks.send(tenant, kind, {"dispute_id": dispute_id, **detail}, dispute_id)
        if sent:
            self._note(tenant, dispute_id, "webhooks.sent", {"event": kind, "deliveries": sent})

    def _to_helpdesk(self, tenant, dispute_id, kind, detail):
        fd = self.helpdesk(tenant) if self.helpdesk else None
        if not fd:
            return
        link = self._link(tenant, dispute_id, "freshdesk")
        if kind == "dispute.filed" and not link:
            d = self.store.one(tenant, "SELECT * FROM disputes WHERE tenant_id=? AND dispute_id=?", tenant, dispute_id)
            tid = fd.create_ticket(tenant, d)
            with self.store.tx(tenant) as db:
                db.execute("INSERT INTO external_links (tenant_id, dispute_id, system, external_id) VALUES (?,?,?,?) "
                           "ON CONFLICT DO NOTHING", (tenant, dispute_id, "freshdesk", str(tid)))
            self._note(tenant, dispute_id, "helpdesk.ticket_created", {"system": "freshdesk", "ticket": tid})
        elif link and kind == "dispute.decided":
            r = self.store.one(tenant, "SELECT resolution, customer_reply, internal_note, decision_action FROM "
                               "dispute_results WHERE tenant_id=? AND dispute_id=?", tenant, dispute_id)
            fd.decided(int(link["external_id"]), r)
            self._note(tenant, dispute_id, "helpdesk.updated", {"ticket": int(link["external_id"]), "event": kind})
        elif link and kind == "approval.decided":
            fd.approval_decided(int(link["external_id"]), detail)
            self._note(tenant, dispute_id, "helpdesk.updated", {"ticket": int(link["external_id"]), "event": kind})
        elif link and kind == "customer.followup":
            fd.reply(int(link["external_id"]), detail["text"])
            self._note(tenant, dispute_id, "helpdesk.updated", {"ticket": int(link["external_id"]), "event": kind})
        elif link and kind == "dispute.failed":
            fd.failed(int(link["external_id"]), detail.get("reason", "unknown"))
            self._note(tenant, dispute_id, "helpdesk.updated", {"ticket": int(link["external_id"]), "event": kind})

    def _to_slack(self, tenant, dispute_id, kind, detail):
        channel = self.slack_channel(tenant) if (self.slack and self.slack_channel) else None
        if not channel:
            return
        if kind == "approval.requested":
            msg = self.slack.post_approval(channel, tenant, detail)
            with self.store.tx(tenant) as db:
                db.execute("SELECT record_slack_message(?,?,?)", (msg["channel"], msg["ts"], detail["approval_id"]))
                db.execute("INSERT INTO external_links (tenant_id, dispute_id, system, external_id, detail) "
                           "VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING",
                           (tenant, dispute_id, "slack", msg["ts"], json.dumps({"channel": msg["channel"]})))
            self._note(tenant, dispute_id, "slack.approval_posted", msg)
        elif kind == "approval.decided":
            link = self._link(tenant, dispute_id, "slack")
            if link:
                ch = (link["detail"] if isinstance(link["detail"], dict) else json.loads(link["detail"]))["channel"]
                self.slack.show_outcome(ch, link["external_id"], tenant, detail["approval"], detail["status"],
                                        detail.get("slack_user") or "", (detail.get("credit") or {}).get("external_id"))
                if not detail.get("slack_user"):
                    self.slack.notice(ch, link["external_id"], f"Decided in {detail.get('via')} by {detail.get('decided_by')}")
                self._note(tenant, dispute_id, "slack.card_updated", {"status": detail["status"]})


class Approvals:
    """The one way an approval is decided, whichever front end the approver used."""

    def __init__(self, store, decisions: DecisionService, hub: Hub):
        self.store, self.decisions, self.hub = store, decisions, hub

    def pending(self, tenant: str, approval_id: str) -> dict | None:
        return self.store.one(tenant, "SELECT a.approval_id, a.dispute_id, a.credit_minor, a.reason, a.decision_hash, "
                              "a.status, d.invoice_id, d.root_cause, d.subtype FROM approvals a JOIN decisions d ON "
                              "d.tenant_id=a.tenant_id AND d.dispute_id=a.dispute_id WHERE a.tenant_id=? AND "
                              "a.approval_id=?", tenant, approval_id)

    def decide(self, tenant: str, approval_id: str, approve: bool, by: str, amount: int, decision_hash: str,
               via: str, slack_user: str | None = None) -> dict:
        a = self.pending(tenant, approval_id)
        if not a:
            raise PolicyViolation("approval not found for this tenant")
        res = self.decisions.decide_approval(tenant, approval_id, approve, by, amount, decision_hash)
        # Money may have moved: from here on nothing may turn this into an error for the approver.
        try:
            self._announce(tenant, a, res, by, via, slack_user)
        except Exception:
            log.error("approval %s decided but its events failed: %s", approval_id, traceback.format_exc(limit=3))
        return res

    def _announce(self, tenant, a, res, by, via, slack_user):
        approval_id = a["approval_id"]
        detail = {"approval_id": approval_id, "status": res["status"], "decided_by": by, "via": via,
                  "credit": res.get("credit"), "approval": {k: a[k] for k in ("approval_id", "dispute_id", "credit_minor",
                                                                              "reason", "root_cause", "subtype",
                                                                              "invoice_id")},
                  "slack_user": slack_user,
                  "customer_followup": approval_followup(res["status"] == "approved", a["credit_minor"], res.get("credit"))}
        self.hub.emit(tenant, a["dispute_id"], "approval.decided", detail)
        if (res.get("credit") or {}).get("status") == "issued":
            self.hub.emit(tenant, a["dispute_id"], "credit.issued", {"credit": res["credit"], "approval_id": approval_id})


def approval_followup(approved: bool, credit_minor: int, credit: dict | None) -> str:
    """The customer's first reply said the credit was pending review; this tells them the outcome. Written by code
    from the recorded decision, so it can only state what actually happened."""
    amount = f"USD {credit_minor / 100:,.2f}"
    ext = str((credit or {}).get("external_id") or "")
    if approved and (credit or {}).get("status") == "issued":
        how = ("refunded to the original payment method" if ext.startswith("re_")
               else "issued as a credit note on your invoice")
        body = f"Our billing team has approved the correction. A credit of {amount} has been {how}."
    elif approved:
        body = (f"Our billing team has approved the credit of {amount}. We will confirm here as soon as it has been "
                f"applied to your account.")
    else:
        body = (f"Our billing team reviewed the credit of {amount} described in our earlier reply and did not approve "
                f"it. A member of the team will contact you directly about this invoice.")
    return f"Hello,\n\nAn update on your billing question. {body}\n\nBest regards,\nBilling Team"


def already_credited_reply(src, invoice_id: str, action: dict, reply: str | None, note: str | None):
    """Deterministic customer reply for an invoice whose error was already credited; the agents' draft is kept in
    the internal note for the record."""
    try:
        number = src.invoice(invoice_id).get("number") or invoice_id
    except Exception:
        number = invoice_id
    amount = f"{(action.get('credit_minor') or 0) / 100:,.2f}"
    text = (f"Hello,\n\nThank you for following up on invoice {number}. We checked it again and the error you "
            f"describe was already corrected when it was first raised: a credit of USD {amount} has been applied to "
            f"this invoice. That credit covers this request too, so no further credit is due and nothing else is "
            f"needed from you.\n\nIf you see a different problem on this invoice, reply here and tell us what looks "
            f"wrong.\n\nBest regards,\nBilling Team")
    note = ((note or "") + "\n\n---\nCustomer reply replaced by the decision service: the invoice was already "
            "credited, so the agents' draft (below) would have read as a second credit.\n\n" + (reply or "(no draft)"))
    return text, note


class DisputeRunner:
    """Runs filed disputes in worker threads. The agent call is injected (`run_agents`), so the same runner drives
    the real orchestrator in production and a recorded agent result in the integration tests."""

    def __init__(self, store, sources: dict, decisions: DecisionService, hub: Hub,
                 run_agents: Callable[[dict, object, Path], dict], workers: int = 2):
        self.store, self.sources, self.decisions, self.hub = store, sources, decisions, hub
        self.run_agents = run_agents
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="dispute")
        self._inflight: set[str] = set()
        self._lock = threading.Lock()

    def submit(self, tenant: str, rec: dict):
        with self._lock:
            if rec["dispute_id"] in self._inflight:
                return None
            self._inflight.add(rec["dispute_id"])
        return self.pool.submit(self._run, tenant, rec)

    def _set_status(self, tenant, did, status):
        with self.store.tx(tenant) as db:
            db.execute("UPDATE disputes SET status=? WHERE tenant_id=? AND dispute_id=?", (status, tenant, did))

    def _run(self, tenant: str, rec: dict):
        did = rec["dispute_id"]
        try:
            self._set_status(tenant, did, "running")
            self.hub.emit(tenant, did, "agents.started", {})
            d = {"dispute_id": did, "tenant": tenant, "customer": rec["customer"], "invoice": rec["invoice"],
                 "message": rec["message"], "subject": rec.get("subject") or "Billing dispute",
                 "filed_at": rec["filed_at"], "channel": rec["channel"]}
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                summary = self.run_agents(d, self.sources[tenant], out)
                reply = (out / "customer_reply.md").read_text() if (out / "customer_reply.md").exists() else None
                note = (out / "internal_note.md").read_text() if (out / "internal_note.md").exists() else None
            res, action = summary.get("resolution"), summary.get("decision_action") or {}
            if action.get("route") == "already_credited":
                # The agents wrote their reply before the decision service found the invoice already credited
                # (the same error reported again). Customers must not read that as a second credit.
                reply, note = already_credited_reply(self.sources[tenant], rec["invoice"], action, reply, note)
            usage = summary.get("usage") or {}
            cost = (usage.get("list_cost") or {}).get("amount")
            grader = [e.get("result") for e in summary.get("outcome_evaluations") or []]
            with self.store.tx(tenant) as db:
                db.execute("INSERT INTO dispute_results (tenant_id, dispute_id, session_id, stop_reason, resolution, "
                           "customer_reply, internal_note, validator, decision_action, grader, cost_cents, tokens, "
                           "elapsed_s, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,now())",
                           (tenant, did, summary.get("session_id"), summary.get("stop_reason"),
                            json.dumps(res), reply, note, json.dumps(summary.get("validator")),
                            json.dumps(action, default=str), json.dumps(grader),
                            cost, json.dumps(summary.get("tokens_by_agent") or {}), summary.get("elapsed_s")))
            self.hub.emit(tenant, did, "agents.finished", {"session_id": summary.get("session_id"),
                                                           "stop_reason": summary.get("stop_reason"), "grader": grader,
                                                           "cost_cents": cost, "elapsed_s": summary.get("elapsed_s")})
            if not res or "error" in action or not (summary.get("validator") or {}).get("pass"):
                reason = action.get("error") or "; ".join((summary.get("validator") or {}).get("reasons") or []) \
                    or "no valid resolution"
                self._set_status(tenant, did, "failed")
                self.hub.emit(tenant, did, "dispute.failed", {"reason": reason})
                return
            self._set_status(tenant, did, "decided")
            public = {"decision": res.get("decision"), "credit_minor": res.get("credit_minor"),
                      "root_cause": res.get("root_cause"), "subtype": res.get("subtype"), "route": action.get("route"),
                      "approval_id": action.get("approval_id"), "credit": action.get("credit")}
            self.hub.emit(tenant, did, "dispute.decided", public)
            if action.get("approval_id"):
                a = Approvals(self.store, self.decisions, self.hub).pending(tenant, action["approval_id"])
                self.hub.emit(tenant, did, "approval.requested", {k: a[k] for k in (
                    "approval_id", "dispute_id", "credit_minor", "reason", "root_cause", "subtype", "invoice_id")})
            if (action.get("credit") or {}).get("status") == "issued":
                self.hub.emit(tenant, did, "credit.issued", {"credit": action["credit"]})
            for alert in self.decisions.detect_repeats(tenant):
                if did in alert.get("dispute_ids", []):
                    self.hub.emit(tenant, did, "alert.repeated_error", alert)
        except Exception as e:
            log.error("dispute %s failed: %s", did, traceback.format_exc())
            try:
                self._set_status(tenant, did, "failed")
                self.hub.emit(tenant, did, "dispute.failed", {"reason": repr(e)[:300]})
            except Exception:
                log.error("could not record failure for %s", did)
        finally:
            with self._lock:
                self._inflight.discard(did)


def orchestrator_agents(client, lock: dict, tenant_res: dict, decisions: DecisionService, budget_cents: int = 30):
    """The production `run_agents`: the same `run_one` the evaluation runs use."""
    from bda.orchestrator.run_dispute import run_one

    def run(d: dict, src, out: Path) -> dict:
        return run_one(client, d, None, lock, tenant_res, src, out, budget_cents, decisions, ledger=False)
    return run

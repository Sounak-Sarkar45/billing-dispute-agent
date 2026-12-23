"""Freshdesk helpdesk connector (API v2).

Dispute lifecycle -> ticket lifecycle:
  dispute.filed       create a ticket (tags: tenant, dispute id; status Open)
  dispute.decided     private note with the decision, amount, root cause and the agents' internal note;
                      public reply with the customer reply; status Resolved, or Pending when awaiting approval
  approval.decided    private note with who decided; public reply telling the customer the outcome; status Resolved
  dispute.failed      private note; status stays Open for a person

Auth: HTTP Basic with the API key as user name and "X" as password (Freshdesk convention).
Freshdesk needs a requester email. Contact data is never passed to the agents, and the demo must not email anyone,
so the ticket uses a non-deliverable placeholder on the reserved .invalid domain, built from tenant and customer id.
A production tenant would pass the customer's real address from its own records here.
"""
from __future__ import annotations

import html

import httpx

OPEN, PENDING, RESOLVED = 2, 3, 4
PRIORITY = {"low": 1, "medium": 2, "high": 3}


def _money(minor: int | None) -> str:
    return "—" if minor is None else f"USD {minor / 100:,.2f}"


class FreshdeskClient:
    def __init__(self, domain: str, api_key: str, http: httpx.Client | None = None):
        if not domain.endswith(".freshdesk.com") or "/" in domain:
            raise ValueError("domain must look like name.freshdesk.com")
        self.base = f"https://{domain}/api/v2"
        self.http = http or httpx.Client(timeout=15)
        self.auth = (api_key, "X")

    def _req(self, method: str, path: str, json: dict) -> dict:
        r = self.http.request(method, self.base + path, json=json, auth=self.auth)
        if r.status_code >= 300:
            raise RuntimeError(f"freshdesk {method} {path} -> {r.status_code}: {r.text[:300]}")
        return r.json() if r.content else {}

    def create_ticket(self, tenant: str, dispute: dict) -> int:
        amount_hint = dispute.get("invoice_id", "")
        body = (f"<p><b>Billing dispute {html.escape(dispute['dispute_id'])}</b> filed via {html.escape(dispute['channel'])}.</p>"
                f"<p>Tenant: {html.escape(tenant)}<br>Customer: {html.escape(dispute['customer_id'])}<br>"
                f"Invoice: {html.escape(amount_hint)}</p>"
                f"<p><i>Customer message (untrusted):</i></p><blockquote>{html.escape(dispute['message'])}</blockquote>"
                "<p>The billing dispute agent is working on it; this ticket is updated automatically.</p>")
        t = self._req("POST", "/tickets", {
            "subject": f"[{tenant}] {dispute.get('subject') or 'Billing dispute'} ({dispute['dispute_id']})",
            "description": body,
            "email": f"{dispute['customer_id'].lower()}@{tenant}.customers.invalid",
            "status": OPEN, "priority": PRIORITY["medium"], "source": 2,
            "tags": ["billing-dispute", tenant, dispute["dispute_id"]],
        })
        return int(t["id"])

    def decided(self, ticket_id: int, result: dict) -> None:
        res, action = result.get("resolution") or {}, result.get("decision_action") or {}
        route = action.get("route")
        credit = (action.get("credit") or {})
        lines = [f"<b>Decision:</b> {html.escape(str(res.get('decision')))}",
                 f"<b>Amount:</b> {_money(res.get('credit_minor'))}",
                 f"<b>Root cause:</b> {html.escape(str(res.get('root_cause')))} / {html.escape(str(res.get('subtype')))}",
                 f"<b>Route:</b> {html.escape(str(route))}"]
        if credit:
            lines.append(f"<b>Credit issued:</b> {html.escape(str(credit.get('external_id')))}")
        if action.get("approval_id"):
            lines.append(f"<b>Awaiting approval:</b> {html.escape(action['approval_id'])}")
        note = "<br>".join(lines)
        if result.get("internal_note"):
            note += "<hr><pre>" + html.escape(result["internal_note"][:8000]) + "</pre>"
        self._req("POST", f"/tickets/{ticket_id}/notes", {"body": note, "private": True})
        if result.get("customer_reply"):
            self._req("POST", f"/tickets/{ticket_id}/reply",
                      {"body": "<pre>" + html.escape(result["customer_reply"][:8000]) + "</pre>"})
        self._req("PUT", f"/tickets/{ticket_id}", {"status": PENDING if route == "approval" else RESOLVED})

    def approval_decided(self, ticket_id: int, decision: dict) -> None:
        txt = (f"<b>Approval {html.escape(decision['approval_id'])}:</b> {html.escape(decision['status'])} "
               f"by {html.escape(decision.get('decided_by') or '?')}")
        if (decision.get("credit") or {}).get("external_id"):
            txt += f"<br><b>Credit issued:</b> {html.escape(decision['credit']['external_id'])}"
        self._req("POST", f"/tickets/{ticket_id}/notes", {"body": txt, "private": True})
        if decision.get("customer_followup"):   # the first reply said "pending review": tell the customer the outcome
            self.reply(ticket_id, decision["customer_followup"])
        self._req("PUT", f"/tickets/{ticket_id}", {"status": RESOLVED})

    def reply(self, ticket_id: int, text: str) -> None:
        self._req("POST", f"/tickets/{ticket_id}/reply", {"body": "<pre>" + html.escape(text[:4000]) + "</pre>"})

    def failed(self, ticket_id: int, reason: str) -> None:
        self._req("POST", f"/tickets/{ticket_id}/notes",
                  {"body": f"<b>Automatic resolution failed:</b> {html.escape(reason[:500])}. Needs a person.",
                   "private": True})

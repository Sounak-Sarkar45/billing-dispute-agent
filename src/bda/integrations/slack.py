"""Slack approvals.

When a decision needs a person, the server posts an approval card to the tenant's approvals channel with
Approve / Reject buttons. A click comes back to POST /slack/interactions, which:
  1. verifies Slack's request signature (signing secret, v0 HMAC-SHA256, timestamp within five minutes);
  2. resolves tenant and approval from the server's own record of the message it posted (channel + ts),
     never from the button's value;
  3. checks the clicking Slack user is an approver for that tenant;
  4. decides through the decision service with the amount and decision hash recorded at posting time,
     so the card can only approve what it showed;
  5. replaces the card with the outcome.
"""
from __future__ import annotations

import hashlib
import hmac
import time

import httpx

TOLERANCE_S = 300


def verify_signature(signing_secret: str, timestamp: str, body: bytes, signature: str, now: int | None = None) -> bool:
    try:
        ts = int(timestamp)
    except (TypeError, ValueError):
        return False
    now = int(time.time()) if now is None else now
    if abs(now - ts) > TOLERANCE_S:
        return False
    base = b"v0:" + timestamp.encode() + b":" + body
    expected = "v0=" + hmac.new(signing_secret.encode(), base, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature or "")


def _money(minor: int) -> str:
    return f"USD {minor / 100:,.2f}"


REASON = {"above_approval_limit": "above the tenant's approval limit",
          "outside_refund_window": "outside the refund window"}


def approval_blocks(tenant: str, a: dict) -> list[dict]:
    """a: approval_id, dispute_id, credit_minor, reason, root_cause, subtype, invoice_id."""
    return [
        {"type": "header", "text": {"type": "plain_text", "text": f"Credit approval · {tenant}"}},
        {"type": "section", "fields": [
            {"type": "mrkdwn", "text": f"*Dispute*\n{a['dispute_id']}"},
            {"type": "mrkdwn", "text": f"*Amount*\n{_money(a['credit_minor'])}"},
            {"type": "mrkdwn", "text": f"*Root cause*\n{a.get('root_cause')} / {a.get('subtype')}"},
            {"type": "mrkdwn", "text": f"*Why approval*\n{REASON.get(a['reason'], a['reason'])}"},
            {"type": "mrkdwn", "text": f"*Invoice*\n{a.get('invoice_id')}"},
            {"type": "mrkdwn", "text": f"*Approval*\n{a['approval_id']}"},
        ]},
        {"type": "context", "elements": [{"type": "mrkdwn", "text":
            "Amount recalculated in code and checked against the tenant's policy. Approving issues this exact amount."}]},
        {"type": "actions", "block_id": "decide", "elements": [
            {"type": "button", "action_id": "approve", "style": "primary", "value": a["approval_id"],
             "text": {"type": "plain_text", "text": "Approve"},
             "confirm": {"title": {"type": "plain_text", "text": "Issue credit?"},
                         "text": {"type": "mrkdwn", "text": f"Issue {_money(a['credit_minor'])} for {a['dispute_id']}."},
                         "confirm": {"type": "plain_text", "text": "Approve"},
                         "deny": {"type": "plain_text", "text": "Cancel"}}},
            {"type": "button", "action_id": "reject", "style": "danger", "value": a["approval_id"],
             "text": {"type": "plain_text", "text": "Reject"}},
        ]},
    ]


def outcome_blocks(tenant: str, a: dict, status: str, by: str, credit_id: str | None) -> list[dict]:
    done = "Approved" if status == "approved" else "Rejected"
    line = f"*{done}* by <@{by}> · {_money(a['credit_minor'])} for {a['dispute_id']}"
    if credit_id:
        line += f" · credit `{credit_id}`"
    return [{"type": "header", "text": {"type": "plain_text", "text": f"Credit approval · {tenant}"}},
            {"type": "section", "text": {"type": "mrkdwn", "text": line}}]


class SlackClient:
    def __init__(self, bot_token: str, http: httpx.Client | None = None):
        self.http = http or httpx.Client(timeout=10)
        self.headers = {"Authorization": f"Bearer {bot_token}", "Content-Type": "application/json; charset=utf-8"}

    def _call(self, method: str, payload: dict) -> dict:
        r = self.http.post(f"https://slack.com/api/{method}", json=payload, headers=self.headers)
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(f"slack {method}: {data.get('error')}")
        return data

    def post_approval(self, channel: str, tenant: str, a: dict) -> dict:
        d = self._call("chat.postMessage", {"channel": channel, "blocks": approval_blocks(tenant, a),
                                            "text": f"Credit approval needed: {a['dispute_id']} {_money(a['credit_minor'])}"})
        return {"channel": d["channel"], "ts": d["ts"]}

    def show_outcome(self, channel: str, ts: str, tenant: str, a: dict, status: str, by: str, credit_id: str | None):
        self._call("chat.update", {"channel": channel, "ts": ts, "blocks": outcome_blocks(tenant, a, status, by, credit_id),
                                   "text": f"{status}: {a['dispute_id']}"})

    def notice(self, channel: str, ts: str, text: str):
        self._call("chat.postMessage", {"channel": channel, "thread_ts": ts, "text": text})

"""Assembles the service: store, decision service, event hub, approvals, runner and the API.

Production (`bda.api.main`) and the integration tests call the same `build`, so the tests exercise the real
wiring; only the agent step and the outside HTTP endpoints are supplied by the caller.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import httpx

from bda.api.app import Settings, create_app
from bda.decisions.service import DecisionService
from bda.integrations.freshdesk import FreshdeskClient
from bda.integrations.slack import SlackClient
from bda.integrations.webhooks import WebhookSender
from bda.runner.hosted import Approvals, DisputeRunner, Hub


@dataclass
class Service:
    app: object
    store: object
    decisions: DecisionService
    hub: Hub
    approvals: Approvals
    runner: DisputeRunner


def build(store, sources: dict, writers: dict, settings: Settings,
          run_agents_factory: Callable[[DecisionService], Callable],
          slack_token: str | None = None, freshdesk_keys: dict[str, str] | None = None,
          http: httpx.Client | None = None, webhook_backoff_s: float = 2.0, workers: int = 2) -> Service:
    http = http or httpx.Client(timeout=15)
    decisions = DecisionService(store, writers, {t: src.policy["approval_limit_minor"] for t, src in sources.items()})
    freshdesk_keys = freshdesk_keys or {}

    def settings_row(tenant):
        return store.one(tenant, "SELECT freshdesk_domain, freshdesk_key_ref, slack_channel FROM tenant_settings "
                         "WHERE tenant_id=?", tenant) or {}

    def helpdesk(tenant):
        s = settings_row(tenant)
        key = freshdesk_keys.get(s.get("freshdesk_key_ref") or "")
        return FreshdeskClient(s["freshdesk_domain"], key, http) if s.get("freshdesk_domain") and key else None

    hub = Hub(store, webhooks=WebhookSender(store, http, backoff_s=webhook_backoff_s), helpdesk=helpdesk,
              slack=SlackClient(slack_token, http) if slack_token else None,
              slack_channel=lambda t: settings_row(t).get("slack_channel"))
    approvals = Approvals(store, decisions, hub)
    runner = DisputeRunner(store, sources, decisions, hub, run_agents_factory(decisions), workers=workers)
    app = create_app(store, sources, settings, decisions=decisions, runner=runner, approvals=approvals, hub=hub,
                     slack_http=http)
    return Service(app, store, decisions, hub, approvals, runner)

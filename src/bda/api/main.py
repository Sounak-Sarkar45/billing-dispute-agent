"""Production entry point (Cloud Run): `uvicorn bda.api.main:app`.

Everything secret comes from the environment (Secret Manager on Cloud Run):
  BDA_DATABASE_URL           application-role connection string (row-level security applies)
  BDA_SERVER_SECRET          signs console sessions
  ANTHROPIC_API_KEY          agent sessions (Managed Agents)
  STRIPE_READ_TENANT_{A,B,C} / STRIPE_WRITE_TENANT_{A,B,C}
  FRESHDESK_API_KEY          helpdesk (key reference "fd_main" in tenant_settings)
  SLACK_BOT_TOKEN, SLACK_SIGNING_SECRET
  DEMO_WIDGET_KEY_TENANT_{A,B,C}  "<key id>:<private key>" for the labelled demo host pages only (optional)
Non-secret ids (agents, environment, vaults, memory stores, Stripe id maps) ship in the image under config/ and data/.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import anthropic

from bda.api.app import Settings
from bda.api.wiring import build
from bda.decisions.store import PgStore
from bda.engine import load_policies
from bda.engine.stripe_source import StripeBillingSource, StripeCreditWriter
from bda.runner.hosted import orchestrator_agents

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("bda.main")
ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "synthetic"
TENANTS = ("tenant-a", "tenant-b", "tenant-c")


def _env(name: str, required: bool = True) -> str | None:
    v = os.environ.get(name, "").strip()
    if required and not v:
        raise RuntimeError(f"missing environment variable {name}")
    return v or None


def _recover(store) -> None:
    """A dispute left running by a stopped instance is handed to a person, never silently retried (it may already
    have reached the decision step; a person checks the timeline)."""
    for t in TENANTS:
        stuck = store.all(t, "SELECT dispute_id FROM disputes WHERE tenant_id=? AND status IN ('received','running') "
                          "AND created_at < now() - interval '20 minutes'", t)
        for r in stuck:
            with store.tx(t) as db:
                db.execute("UPDATE disputes SET status='failed' WHERE tenant_id=? AND dispute_id=?", (t, r["dispute_id"]))
                db.execute("INSERT INTO dispute_events (tenant_id, dispute_id, kind, detail) VALUES (?,?,?,?)",
                           (t, r["dispute_id"], "dispute.failed", json.dumps({"reason": "service restarted mid-run"})))
            log.warning(json.dumps({"event": "recovered_stuck_dispute", "tenant": t, "dispute": r["dispute_id"]}))


def create() -> object:
    pol = load_policies(DATA)
    letter = lambda t: t[-1].upper()
    sources = {t: StripeBillingSource(t, pol[t], _env(f"STRIPE_READ_TENANT_{letter(t)}"), DATA) for t in TENANTS}
    writers = {t: StripeCreditWriter(_env(f"STRIPE_WRITE_TENANT_{letter(t)}")) for t in TENANTS}
    store = PgStore(_env("BDA_DATABASE_URL"))
    lock = json.loads((ROOT / "config" / "agents.lock.json").read_text())
    tenant_res = json.loads((ROOT / "config" / "tenant_resources.json").read_text())
    client = anthropic.Anthropic(api_key=_env("ANTHROPIC_API_KEY"), max_retries=3)
    demo = {}
    for t in TENANTS:
        v = _env(f"DEMO_WIDGET_KEY_TENANT_{t[-1].upper()}", required=False)
        if v:
            kid, priv = v.split(":", 1)
            demo[t] = (kid, priv)
    settings = Settings(server_secret=_env("BDA_SERVER_SECRET"), slack_signing_secret=_env("SLACK_SIGNING_SECRET", False),
                        secure_cookies=True, demo_widget_keys=demo)
    svc = build(store, sources, writers, settings,
                lambda decisions: orchestrator_agents(client, lock, tenant_res, decisions,
                                                      budget_cents=int(os.environ.get("BDA_BUDGET_CENTS", "30"))),
                slack_token=_env("SLACK_BOT_TOKEN", False),
                freshdesk_keys={"fd_main": _env("FRESHDESK_API_KEY", False)} if _env("FRESHDESK_API_KEY", False) else {},
                workers=int(os.environ.get("BDA_WORKERS", "2")))
    _recover(store)
    log.info(json.dumps({"event": "started", "tenants": list(TENANTS), "slack": bool(_env("SLACK_BOT_TOKEN", False)),
                         "freshdesk": bool(_env("FRESHDESK_API_KEY", False)), "demo_widget": sorted(demo)}))
    return svc.app


app = create()

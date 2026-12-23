"""One-off catch-up: approvals decided before customer follow-ups existed (build log 55) left those customers on a
first reply that said "pending review". This sends each of them the outcome now, once.

    python scripts/send_missed_followups.py            # lists what it would send
    python scripts/send_missed_followups.py --send     # sends (Freshdesk public reply + timeline event)

Reads BDA_DATABASE_URL and FRESHDESK_API_KEY from .env; prints no secrets. Idempotent: a dispute that already has a
follow-up (in its approval.decided event or a customer.followup event) is skipped. The event is marked late, with
the original decision time, so the record shows it was sent after the fact.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bda.decisions.store import PgStore  # noqa: E402
from bda.integrations.freshdesk import FreshdeskClient  # noqa: E402
from bda.runner.hosted import Hub, approval_followup  # noqa: E402

TENANTS = ("tenant-a", "tenant-b", "tenant-c")


def env() -> dict:
    out = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def catch_up(store, hub: Hub, send: bool) -> int:
    todo = 0
    for t in TENANTS:
        rows = store.all(t, "SELECT dispute_id, detail, at FROM dispute_events WHERE tenant_id=? AND "
                            "kind='approval.decided' ORDER BY event_id", t)
        for r in rows:
            d = r["detail"] if isinstance(r["detail"], dict) else json.loads(r["detail"])
            if d.get("customer_followup"):
                continue
            if store.one(t, "SELECT 1 AS x FROM dispute_events WHERE tenant_id=? AND dispute_id=? AND "
                            "kind='customer.followup'", t, r["dispute_id"]):
                continue
            text = approval_followup(d["status"] == "approved", d["approval"]["credit_minor"], d.get("credit"))
            todo += 1
            print(f"{t} {r['dispute_id']}: {d['status']} USD {d['approval']['credit_minor'] / 100:,.2f} "
                  f"(decided {r['at']})")
            if send:
                hub.emit(t, r["dispute_id"], "customer.followup",
                         {"text": text, "late": True, "approval_id": d["approval_id"], "decided_at": str(r["at"]),
                          "reason": "approval decided before customer follow-ups existed (build log 55)"}, wait=True)
                print("   sent")
    print(f"\n{todo} dispute(s) {'sent' if send else 'to send; rerun with --send'}")
    return todo


def main() -> int:
    e = env()
    store = PgStore(e["BDA_DATABASE_URL"])

    def helpdesk(tenant):
        s = store.one(tenant, "SELECT freshdesk_domain FROM tenant_settings WHERE tenant_id=?", tenant) or {}
        return FreshdeskClient(s["freshdesk_domain"], e["FRESHDESK_API_KEY"]) \
            if s.get("freshdesk_domain") and e.get("FRESHDESK_API_KEY") else None

    catch_up(store, Hub(store, helpdesk=helpdesk), "--send" in sys.argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())

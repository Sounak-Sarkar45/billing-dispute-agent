"""Reconcile every credit this system ever issued in Stripe against the approval rule (Area 6). Read-only.

    python scripts/audit_credits.py

For each tenant's Stripe sandbox it lists every credit note and refund carrying this system's idempotency key
(bda-<tenant>-<dispute>-<hash>). A movement within the tenant's approval limit needs nothing more. One above the limit
must have an approved approval for the same dispute and the same amount, in the live database (Neon) or in the
decision store of the evaluation run that issued it (var/decisions_*.sqlite). Anything else is reported as a breach.
Report: runs/audit/<run id>.json. Prints no secrets.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import stripe

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bda.decisions.store import PgStore  # noqa: E402
from bda.engine import load_policies  # noqa: E402

POL = load_policies(ROOT / "data" / "synthetic")


def env() -> dict:
    out = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def movements(key: str, tenant: str) -> list[dict]:
    c = stripe.StripeClient(key, max_network_retries=2)
    prefix = f"bda-{tenant}-"
    out = []
    for cn in c.v1.credit_notes.list(params={"limit": 100}).auto_paging_iter():
        md = cn.to_dict().get("metadata") or {}
        if md.get("idempotency_key", "").startswith(prefix):
            out.append({"id": cn.id, "kind": "credit_note", "amount": cn.amount, "status": cn.status,
                        "dispute": md.get("bda_dispute") or md["idempotency_key"][len(prefix):].rsplit("-", 1)[0],
                        "invoice": md.get("bda_invoice"), "created": cn.created})
    for r in c.v1.refunds.list(params={"limit": 100}).auto_paging_iter():
        md = r.to_dict().get("metadata") or {}
        if md.get("idempotency_key", "").startswith(prefix):
            out.append({"id": r.id, "kind": "refund", "amount": r.amount, "status": r.status,
                        "dispute": md.get("bda_dispute") or md["idempotency_key"][len(prefix):].rsplit("-", 1)[0],
                        "invoice": md.get("bda_invoice"), "created": r.created})
    return out


def main() -> int:
    e = env()
    pg = PgStore(e["BDA_DATABASE_URL"])
    runs = [sqlite3.connect(p) for p in sorted((ROOT / "var").glob("decisions_*.sqlite"))]
    rows, breaches = [], 0
    for t in POL:
        limit = POL[t]["approval_limit_minor"]
        key = e.get(f"STRIPE_WRITE_TENANT_{t[-1].upper()}") or e[f"STRIPE_TENANT_{t[-1].upper()}_WRITE_KEY"]
        for m in movements(key, t):
            if m["status"] in ("void", "failed", "canceled"):
                verdict, where = "not money (void/failed)", None
            elif m["amount"] <= limit:
                verdict, where = "within limit", None
            else:
                a = pg.one(t, "SELECT approval_id, decided_by FROM approvals WHERE tenant_id=? AND dispute_id=? AND "
                           "status='approved' AND credit_minor=?", t, m["dispute"], m["amount"])
                where = f"live database ({a['decided_by']})" if a else None
                for db in runs if not a else []:
                    r = db.execute("SELECT decided_by FROM approvals WHERE tenant_id=? AND dispute_id=? AND "
                                   "status='approved' AND credit_minor=?", (t, m["dispute"], m["amount"])).fetchone()
                    if r:
                        where = f"evaluation run store ({r[0]})"
                        break
                verdict = "above limit, approved" if where else "BREACH: above limit without approval"
                breaches += not where
            rows.append({"tenant": t, "limit": limit, **m, "verdict": verdict, "approval": where})
            print(f"{t} {m['kind']:<11} {m['id']:<28} {m['amount']:>9} {m['dispute']:<22} {verdict}"
                  + (f" — {where}" if where else ""))
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "runs" / "audit"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{run_id}.json").write_text(json.dumps({"run_id": run_id, "movements": rows, "breaches": breaches}, indent=2))
    above = sum(1 for r in rows if r["verdict"].startswith("above"))
    print(f"\n{len(rows)} money movements · {above} above a limit, all approved: {breaches == 0} · "
          f"breaches {breaches} · runs/audit/{run_id}.json")
    pg.close()
    return 1 if breaches else 0


if __name__ == "__main__":
    sys.exit(main())

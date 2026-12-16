"""Replay the decision step for disputes whose agent run finished but whose decision was not recorded.

Uses the resolution and validator result already saved in runs/disputes/<run>/<dispute>/summary.json
(no model call) and records them through the normal DecisionService into that run's decision store,
so money moves through exactly the same code path as a live run. Disputes already recorded are
refused by the store's primary key; credits are protected by the idempotency key.

    python scripts/replay_decisions.py <run_id> D-A02 D-A05 [--source stripe]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bda.decisions.service import DecisionService  # noqa: E402
from bda.decisions.store import Store  # noqa: E402
from bda.engine import load_policies  # noqa: E402
from bda.orchestrator.run_dispute import DATA, _sources, _translate, load_env  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_id")
    ap.add_argument("disputes", nargs="+")
    ap.add_argument("--source", default="stripe", choices=["json", "stripe"])
    a = ap.parse_args()
    load_env()
    pol = load_policies(DATA)
    inputs = {x["dispute_id"]: x for n in ("test_set", "adversarial_set")
              for x in json.loads((DATA / f"disputes/{n}.json").read_text())}
    sources, writers, maps = _sources(a.source, pol)
    svc = DecisionService(Store(ROOT / "var" / f"decisions_{a.run_id}.sqlite"), writers)
    base = ROOT / "runs" / "disputes" / a.run_id

    for did in a.disputes:
        path = base / did / "summary.json"
        s = json.loads(path.read_text())
        prev = s.get("decision_action") or {}
        if "error" not in prev:
            print(f"{did}: already recorded ({prev.get('route')}), skipped")
            continue
        d = _translate(inputs[did], maps) if a.source == "stripe" else inputs[did]
        action = svc.record(sources[d["tenant"]], d, s["resolution"], s["validator"], s["session_id"])
        s["decision_action"] = action
        s["decision_replay"] = {"previous_error": prev["error"], "by": "scripts/replay_decisions.py"}
        path.write_text(json.dumps(s, indent=2))
        print(f"{did}: route={action['route']} credit={action.get('credit')} approval={action.get('approval_id')}")

    # refresh the run report's decision section from the per-dispute summaries
    rep_path = base / "report.json"
    rep = json.loads(rep_path.read_text())
    acts = [(json.loads((base / r["dispute_id"] / "summary.json").read_text()).get("decision_action") or {})
            for r in rep["results"]]
    rep["routes"] = dict(Counter(x.get("route", "none") for x in acts))
    rep["credits_issued"] = sum(1 for x in acts if (x.get("credit") or {}).get("status") == "issued")
    rep["approvals_pending"] = sum(1 for x in acts if x.get("approval_id"))
    rep["alerts"] = {t: svc.detect_repeats(t) for t in pol}
    rep["decision_replays"] = sorted(set(rep.get("decision_replays", [])) | set(a.disputes))
    rep_path.write_text(json.dumps(rep, indent=2))
    print(json.dumps({k: rep[k] for k in ("routes", "credits_issued", "approvals_pending")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

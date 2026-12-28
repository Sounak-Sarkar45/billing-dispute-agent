"""Walkthrough generator (Area 7): every model request of every thread is one step, and the steps plus runtime plus
the outcome grader add up to the session's own usage."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import walkthrough as wt  # noqa: E402
from cost_report import session_cost  # noqa: E402

RUN = ROOT / "runs" / "disputes" / "20261226T172354Z"
DISPUTES = sorted(p for p in RUN.glob("D-*") if (p / "events.jsonl").exists()) if RUN.exists() else []


@pytest.mark.skipif(not DISPUTES, reason="recorded run not present")
@pytest.mark.parametrize("d", DISPUTES, ids=[p.name for p in DISPUTES])
def test_steps_cover_every_request_and_reconcile(d):
    meta, sev, threads = wt.from_run(d)
    rows = wt.steps(threads, wt.thread_names(sev, *threads.values()))
    s = json.loads((d / "summary.json").read_text())
    assert len(rows) == sum(a["requests"] for a in s["tokens_by_agent"].values())
    assert sum(r["out"] for r in rows) == sum(a["output_tokens"] for a in s["tokens_by_agent"].values())
    c = session_cost(s["usage"])
    assert sum(r["cost"] for r in rows) + c["parts"]["runtime"] <= c["total"] + 1e-9   # the rest is the grader
    md = wt.render(meta, rows, sev)
    assert "| 1 |" in md and "Session total" in md and "message to" in md

"""Exact cost per dispute for recorded runs, from tokens and running time (Area 6).

The platform's `list_cost` is rounded to whole cents, too coarse to measure a 40% change on a 2-3 cent dispute, so
this recomputes cost from each session's recorded usage at published prices:

  Claude Haiku 5.5 (prompts up to 100k tokens), USD per million tokens:
    input 0.10 · output 0.50 · 5-minute cache write 0.125 · 1-hour cache write 0.20 · cache read 0.01
  Claude Managed Agents session runtime: USD 0.08 per session-hour while `running`.
  Source: platform.claude.com/docs/en/about-claude/pricing (checked 26 Dec 2026).

    python scripts/cost_report.py runs/disputes/20261216T171115Z [runs/disputes/<new run> ...]
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

PRICE = {"input": 0.10, "output": 0.50, "cw5m": 0.125, "cw1h": 0.20, "cache_read": 0.01}   # per MTok
RUNTIME_PER_HOUR = 0.08


def session_cost(usage: dict) -> dict:
    cc = usage.get("cache_creation") or {}
    tok = {"input": usage.get("input_tokens") or 0, "output": usage.get("output_tokens") or 0,
           "cw5m": cc.get("ephemeral_5m_input_tokens") or 0, "cw1h": cc.get("ephemeral_1h_input_tokens") or 0,
           "cache_read": usage.get("cache_read_input_tokens") or 0}
    parts = {k: tok[k] * PRICE[k] / 1e6 for k in tok}
    parts["runtime"] = (usage.get("active_seconds") or 0) / 3600 * RUNTIME_PER_HOUR
    return {"tokens": tok, "parts": parts, "total": sum(parts.values())}


def run_report(run_dir: Path) -> dict:
    rows = []
    for f in sorted(run_dir.glob("D-*/summary.json")):      # the 20 test disputes only (attacks excluded)
        s = json.loads(f.read_text())
        c = session_cost(s.get("usage") or {})
        sc = s.get("score") or {}
        rows.append({"dispute": s["dispute_id"], "cost": c["total"], "parts": c["parts"], "tokens": c["tokens"],
                     "elapsed_s": s.get("elapsed_s"), "correct": bool(sc.get("correct")),
                     "grader_rounds": len(s.get("outcome_evaluations") or []),
                     "validator": (s.get("validator") or {}).get("pass")})
    n = len(rows)
    agg = {k: sum(r["parts"][k] for r in rows) / n for k in rows[0]["parts"]} if n else {}
    return {"run": run_dir.name, "disputes": n, "correct": sum(r["correct"] for r in rows),
            "cost_per_dispute": sum(r["cost"] for r in rows) / n if n else 0, "parts_per_dispute": agg,
            "median_s": st.median(r["elapsed_s"] for r in rows) if n else 0,
            "grader_rounds": sum(r["grader_rounds"] for r in rows),
            "validator_pass": sum(1 for r in rows if r["validator"]), "rows": rows}


def main() -> int:
    reps = [run_report(Path(p)) for p in sys.argv[1:]]
    base = reps[0]["cost_per_dispute"] if reps else 0
    for r in reps:
        p = r["parts_per_dispute"]
        change = (r["cost_per_dispute"] / base - 1) * 100 if base else 0
        print(f"{r['run']}: {r['correct']}/{r['disputes']} correct · USD {r['cost_per_dispute']:.4f}/dispute "
              f"({change:+.1f}% vs first) · median {r['median_s']:.0f}s · grader rounds {r['grader_rounds']}")
        print("   " + " · ".join(f"{k} {v:.4f}" for k, v in p.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())

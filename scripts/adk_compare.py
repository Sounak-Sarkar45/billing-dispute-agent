"""Billing Analyst on two platforms, same 20 disputes, same MCP server, same contract (Area 6).

    python scripts/adk_compare.py --local  --ma-run runs/disputes/<v8 run>        # ADK in-process on this machine
    python scripts/adk_compare.py --remote projects/.../reasoningEngines/<id> --ma-run runs/disputes/<v8 run>

ADK side: one Agent Runtime (or local AdkApp) session per dispute, tenant fixed in session state; the analysis is the
agent's structured output. Measured: correct (credit candidate and primary root cause equal the engine's), formula
copied verbatim, tool calls, wall time, tokens and cost at Gemini 3.5 Flash-Lite global prices.
Managed Agents side: the Billing Analyst thread of the same disputes in a recorded run: its analysis.json (from the
write tool input), its tokens and active seconds, cost at Claude Haiku 5.5 prices plus its share of session runtime.

Prices (USD per million tokens; checked 26 Dec 2026):
  Gemini 3.5 Flash-Lite, global, standard: input 0.30, cached input 0.03, output 2.50 (thinking billed as output)
  Claude Haiku 5.5: input 0.10, output 0.50, cache write 5m 0.125, cache read 0.01; runtime 0.08 per session-hour
  Agent Runtime: first 50 vCPU-hours and 100 GiB-hours per month free, then 0.085 per vCPU-hour, 0.009 per GiB-hour.
Report: runs/adk/<run id>/report.json and report.md.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics as st
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "adk"))
from bda.engine import JsonBillingSource, diagnose_invoice, load_policies  # noqa: E402

DATA = ROOT / "data" / "synthetic"
POL = load_policies(DATA)
GEMINI = {"input": 0.30, "cached": 0.03, "output": 2.50}
HAIKU = {"input": 0.10, "output": 0.50, "cache_creation_input_tokens": 0.125, "cache_read_input_tokens": 0.01}


def engine_truth(d):
    g = diagnose_invoice(JsonBillingSource(DATA, d["tenant"], POL[d["tenant"]]), d["invoice"])
    top = max(g["findings"], key=lambda f: f["credit_minor"]) if g["credit_candidate_minor"] else None
    return {"credit": g["credit_candidate_minor"], "root_cause": top["root_cause"] if top else "none",
            "formula": top["formula"] if top else None}


def score(analysis: dict | None, truth: dict) -> dict:
    if not analysis:
        return {"correct": False, "formula_exact": False}
    f = [x for x in analysis.get("findings", []) if x.get("root_cause") == truth["root_cause"]]
    return {"correct": analysis.get("credit_candidate_minor") == truth["credit"]
            and analysis.get("primary_root_cause") == truth["root_cause"],
            "formula_exact": truth["formula"] is None or any(x.get("formula") == truth["formula"] for x in f)}


# ------------------------------------------------------------------ ADK side
async def adk_one(app, d, stripe_ids: dict) -> dict:
    t = d["tenant"]
    inv = stripe_ids.get(d["invoice"], d["invoice"])
    session = await app.async_create_session(user_id=t, state={"tenant": t})
    sid = session["id"] if isinstance(session, dict) else session.id
    tok = {"input": 0, "cached": 0, "output": 0}
    calls, analysis, t0 = 0, None, time.time()
    async for ev in app.async_stream_query(user_id=t, session_id=sid, message=f"Analyse invoice {inv}."):
        um = ev.get("usage_metadata") or {}
        tok["input"] += (um.get("prompt_token_count") or 0) - (um.get("cached_content_token_count") or 0)
        tok["cached"] += um.get("cached_content_token_count") or 0
        tok["output"] += (um.get("candidates_token_count") or 0) + (um.get("thoughts_token_count") or 0)
        for p in (ev.get("content") or {}).get("parts") or []:
            fc = p.get("function_call")
            if fc and fc.get("name") in ("diagnose_dispute", "recalculate_invoice"):
                calls += 1
        sd = (ev.get("actions") or {}).get("state_delta") or {}
        if "analysis" in sd:
            analysis = sd["analysis"] if isinstance(sd["analysis"], dict) else json.loads(sd["analysis"])
    elapsed = time.time() - t0
    try:
        await app.async_delete_session(user_id=t, session_id=sid)
    except Exception:
        pass
    if analysis and stripe_ids:      # compare on dataset ids
        back = {v: k for k, v in stripe_ids.items()}
        analysis["invoice_id"] = back.get(analysis.get("invoice_id"), analysis.get("invoice_id"))
    cost = sum(tok[k] * GEMINI[k] / 1e6 for k in tok)
    return {"analysis": analysis, "tokens": tok, "tool_calls": calls, "elapsed_s": round(elapsed, 1), "cost": cost}


async def run_adk(app, disputes, use_stripe: bool) -> dict:
    maps = {t: json.loads((ROOT / f"data/stripe/{t}_map.json").read_text()) for t in POL} if use_stripe else {}
    out = {}
    # Agent Runtime limits queries per minute per region (each dispute is three: create session, query, delete).
    # The first run (20261228T051810Z) sent four at a time and five disputes got 429 RESOURCE_EXHAUSTED before
    # reaching the model; so two at a time, and a quota refusal waits and retries (it is not an agent error).
    sem = asyncio.Semaphore(2)

    async def one(did, d):
        async with sem:
            for attempt in range(6):
                try:
                    out[did] = await adk_one(app, d, maps.get(d["tenant"], {}))
                    break
                except Exception as e:                       # record, do not hide
                    out[did] = {"error": repr(e)[:300], "analysis": None, "tokens": {}, "tool_calls": 0,
                                "elapsed_s": None, "cost": 0, "quota_retries": attempt}
                    if "429" not in repr(e) and "RESOURCE_EXHAUSTED" not in repr(e):
                        if attempt >= 1:
                            break
                        continue
                    wait = 20 * (attempt + 1)
                    print(f"  ADK {did}: quota limit, retrying in {wait}s", flush=True)
                    await asyncio.sleep(wait)
            print(f"  ADK {did}: {'ok' if out[did].get('analysis') else 'no analysis'} "
                  f"{out[did].get('elapsed_s')}s", flush=True)
    await asyncio.gather(*(one(k, d) for k, d in disputes.items()))
    return out


# ------------------------------------------------------------------ Managed Agents side (recorded run)
def ma_side(run_dir: Path, disputes) -> dict:
    out = {}
    for did in disputes:
        p = run_dir / did
        s = json.loads((p / "summary.json").read_text())
        ba = (s.get("tokens_by_agent") or {}).get("Billing Analyst") or {}
        analysis = None
        for line in (p / "thread_billing_analyst.jsonl").read_text().splitlines():
            e = json.loads(line)
            if e.get("type") == "agent.tool_use" and e.get("name") == "write":
                inp = e.get("input") or {}
                if str(inp.get("file_path", "")).endswith("analysis.json"):
                    try:
                        analysis = json.loads(inp.get("content", ""))
                    except ValueError:
                        pass
        if analysis and analysis.get("invoice_id") != disputes[did]["invoice"]:
            analysis["invoice_id"] = disputes[did]["invoice"]      # Stripe id -> dataset id for scoring
        tok_cost = ((ba.get("input_tokens") or 0) * HAIKU["input"] + (ba.get("output_tokens") or 0) * HAIKU["output"]
                    + (ba.get("cache_creation_input_tokens") or 0) * HAIKU["cache_creation_input_tokens"]
                    + (ba.get("cache_read_input_tokens") or 0) * HAIKU["cache_read_input_tokens"]) / 1e6
        runtime = (ba.get("active_seconds") or 0) / 3600 * 0.08
        out[did] = {"analysis": analysis, "tool_calls": sum((ba.get("tool_calls") or {}).get(n, 0)
                                                             for n in ("diagnose_dispute", "recalculate_invoice")),
                    "elapsed_s": ba.get("active_seconds"), "cost": tok_cost + runtime,
                    "tokens": {k: ba.get(k) for k in ("input_tokens", "output_tokens", "cache_read_input_tokens",
                                                      "cache_creation_input_tokens")}}
    return out


def summarise(name, rows, truths):
    sc = {k: score(v.get("analysis"), truths[k]) for k, v in rows.items()}
    times = [v["elapsed_s"] for v in rows.values() if v.get("elapsed_s")]
    return {"platform": name, "disputes": len(rows), "correct": sum(s["correct"] for s in sc.values()),
            "formula_exact": sum(s["formula_exact"] for s in sc.values()),
            "errors": sum(1 for v in rows.values() if v.get("error")),
            "cost_per_dispute": sum(v["cost"] for v in rows.values()) / len(rows),
            "median_s": st.median(times) if times else None, "max_s": max(times) if times else None,
            "tool_calls_per_dispute": sum(v["tool_calls"] for v in rows.values()) / len(rows), "scores": sc}


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--local", action="store_true")
    g.add_argument("--remote")
    ap.add_argument("--ma-run", required=True)
    ap.add_argument("--project", default=os.environ.get("GOOGLE_CLOUD_PROJECT", "billing-dispute-agent-sounak"))
    ap.add_argument("--region", default="asia-south1")
    a = ap.parse_args()
    disputes = {x["dispute_id"]: x for x in json.loads((DATA / "disputes/test_set.json").read_text())}
    truths = {k: engine_truth(d) for k, d in disputes.items()}
    if a.local:
        os.environ.setdefault("BDA_MCP_TOKENS_FILE", str(ROOT / ".mcp_tokens.json"))
        os.environ.setdefault("GOOGLE_CLOUD_PROJECT", a.project)
        from vertexai.agent_engines import AdkApp
        from billing_analyst.agent import root_agent
        app, where = AdkApp(agent=root_agent), "ADK, local process"
    else:
        import vertexai
        app = vertexai.Client(project=a.project, location=a.region).agent_engines.get(name=a.remote)
        where = f"ADK on Agent Runtime ({a.region})"
    print(f"running {len(disputes)} disputes: {where}")
    adk = asyncio.run(run_adk(app, disputes, use_stripe=True))
    ma = ma_side(ROOT / a.ma_run, disputes)
    rep = {"run_id": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), "adk_where": where, "ma_run": a.ma_run,
           "adk": summarise(where, adk, truths), "managed_agents": summarise("Claude Managed Agents", ma, truths),
           "rows": {k: {"adk": adk[k], "ma": ma[k], "truth": truths[k]} for k in disputes}}
    out = ROOT / "runs" / "adk" / rep["run_id"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(rep, indent=2, default=str))
    lines = [f"# Billing Analyst: ADK vs Managed Agents ({rep['run_id']})", "",
             "| Measure | Managed Agents (Claude Haiku 5.5) | ADK (Gemini 3.5 Flash-Lite) |", "|---|---|---|"]
    m, d = rep["managed_agents"], rep["adk"]
    for label, k, fmt in (("Correct analysis (of 20)", "correct", "{}"), ("Formula copied exactly", "formula_exact", "{}"),
                          ("Errors", "errors", "{}"), ("Cost per dispute (USD)", "cost_per_dispute", "{:.5f}"),
                          ("Median time (s)", "median_s", "{}"), ("Slowest (s)", "max_s", "{}"),
                          ("Engine tool calls per dispute", "tool_calls_per_dispute", "{:.1f}")):
        lines.append(f"| {label} | {fmt.format(m[k]) if m[k] is not None else '—'} | "
                     f"{fmt.format(d[k]) if d[k] is not None else '—'} |")
    (out / "report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nruns/adk/{rep['run_id']}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())

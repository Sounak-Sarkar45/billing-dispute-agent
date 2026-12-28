"""Event-by-event walkthrough of one dispute, with tokens and cost per step (Area 7).

    python scripts/walkthrough.py runs/disputes/20261226T172354Z/D-C01        # a recorded run (no API calls)
    python scripts/walkthrough.py --session sesn_...                           # any session (needs ANTHROPIC_API_KEY)
    python scripts/walkthrough.py --dispute dsp_... --tenant tenant-a          # a dispute filed live (console, widget,
                                                                               # API): looks up its session first

Every model request of every agent thread is one step: when it ended, which agent, what the model did with it (the
tool calls, messages to other agents, or its final message), and its tokens (new input, cache write, cache read,
output) priced as in scripts/cost_report.py. Then the outcome grader's rounds, the code validator, the decision
service's route, and totals per agent reconciled with the session's own usage. Writes walkthrough.md next to the
events (or under runs/walkthrough/<session>/) and prints it.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cost_report import PRICE, RUNTIME_PER_HOUR, session_cost  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _ts(e: dict) -> datetime:
    return datetime.fromisoformat(e["processed_at"].replace("Z", "+00:00"))


def _short(v, n=60) -> str:
    s = v if isinstance(v, str) else json.dumps(v)
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def _action(e: dict, names: dict) -> str | None:
    t = e.get("type")
    if t in ("agent.tool_use", "agent.mcp_tool_use"):
        inp = e.get("input") or {}
        arg = inp.get("file_path") or inp.get("invoice_id") or inp.get("customer_id") or ""
        return f"`{e.get('name')}`" + (f" {_short(arg.split('/')[-1] if '/' in arg else arg, 40)}" if arg else "")
    if t == "agent.thread_message_sent":
        text = "".join(c.get("text", "") for c in e.get("content") or [])
        to = e.get("to_agent_name") or names.get(e.get("to_session_thread_id"), "another agent")
        return f"message to {to}: “{_short(text, 70)}”"
    if t == "agent.message":
        text = "".join(c.get("text", "") for c in e.get("content") or [])
        return f"says: “{_short(text, 80)}”" if text.strip() else None
    return None


def thread_names(*event_lists) -> dict:
    names = {}
    for evs in event_lists:
        for e in evs:
            if e.get("session_thread_id") and e.get("agent_name"):
                names[e["session_thread_id"]] = e["agent_name"]
    return names


def steps(thread_events: dict[str, list[dict]], names: dict) -> list[dict]:
    """One row per model request: its tokens (span.model_request_end) and what it did (events from its start until
    the next request starts: text streams inside the request, tool calls follow it)."""
    rows = []
    for agent, evs in thread_events.items():
        cur = None
        for e in evs:
            t = e.get("type")
            if t == "span.model_request_start":
                cur = {"agent": agent, "at": _ts(e), "input": 0, "cw": 0, "cr": 0, "out": 0, "cost": 0.0,
                       "actions": [], "ends_turn": False}
                rows.append(cur)
            elif cur is None:
                continue
            elif t == "span.model_request_end":
                u = e.get("model_usage") or {}
                cur.update(at=_ts(e), input=u.get("input_tokens") or 0, cw=u.get("cache_creation_input_tokens") or 0,
                           cr=u.get("cache_read_input_tokens") or 0, out=u.get("output_tokens") or 0)
                cur["cost"] = (cur["input"] * PRICE["input"] + cur["cw"] * PRICE["cw5m"]
                               + cur["cr"] * PRICE["cache_read"] + cur["out"] * PRICE["output"]) / 1e6
            elif t == "session.thread_status_idle":
                cur["ends_turn"] = True
            elif a := _action(e, names):
                cur["actions"].append(a)
    return sorted(rows, key=lambda r: r["at"])


def render(meta: dict, rows: list[dict], session_events: list[dict]) -> str:
    start = min([_ts(e) for e in session_events] + [r["at"] for r in rows])
    res, summ = meta.get("resolution") or {}, meta.get("summary") or {}
    task = next((e.get("description") for e in session_events if e.get("type") == "user.define_outcome"), "")
    L = [f"# Walkthrough: {summ.get('dispute_id') or meta['session_id']}", ""]
    L += [f"Session `{meta['session_id']}`, tenant {summ.get('tenant', '?')}, run {meta.get('run', 'live')}.", ""]
    if task:
        L += ["**Task given to the Dispute Lead**", "", "```", task.strip(), "```", ""]
    L += ["## Steps", "", "Each row is one model request. Tokens: new input / cache write / cache read / output.", "",
          "| # | t (s) | Agent | What the model did | Tokens | USD |", "|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        what = "; ".join(r["actions"]) or ("ends its turn and waits" if r["ends_turn"] else "thinks, then continues")
        L.append(f"| {i} | {(r['at'] - start).total_seconds():.1f} | {r['agent']} | {what.replace('|', '/')} | "
                 f"{r['input']:,} / {r['cw']:,} / {r['cr']:,} / {r['out']:,} | {r['cost']:.5f} |")
    grades = [e for e in session_events if e.get("type") == "span.outcome_evaluation_end"]
    if grades:
        L += ["", "## Outcome grader", ""]
        for g in grades:
            L.append(f"- Round {(g.get('iteration') or 0) + 1}, at {(_ts(g) - start).total_seconds():.1f} s: "
                     f"**{g.get('result')}**" + (f". {_short(g.get('explanation') or '', 300)}"
                                                 if g.get("result") != "satisfied" else ""))
    if res:
        L += ["", "## Result", "", f"- Decision **{res.get('decision')}**, root cause {res.get('root_cause')}, credit "
              f"USD {res.get('credit_minor', 0) / 100:,.2f}, approval required: {res.get('requires_approval')}"
              + (f" ({res.get('approval_reason')})" if res.get("approval_reason") else "")]
    if summ.get("validator"):
        v = summ["validator"]
        L.append(f"- Code validator: {'pass' if v.get('pass') else 'blocked: ' + '; '.join(v.get('reasons') or [])}"
                 f" (engine credit USD {(v.get('engine_credit_minor') or 0) / 100:,.2f})")
    if summ.get("decision_action"):
        a = summ["decision_action"]
        L.append(f"- Decision service: route **{a.get('route')}**, status {a.get('status')}"
                 + (f", approval {a.get('approval_id')}" if a.get("approval_id") else "")
                 + (f", Stripe {a.get('external_id')}" if a.get("external_id") else ""))
    if summ.get("score"):
        L.append(f"- Against the gold answer: {json.dumps(summ['score'])}")
    # totals per agent, reconciled with the session's own usage (the difference is the outcome grader)
    L += ["", "## Totals", "", "| Agent | Requests | Output tokens | USD |", "|---|---|---|---|"]
    agents: dict[str, dict] = {}
    for r in rows:
        a = agents.setdefault(r["agent"], {"n": 0, "out": 0, "usd": 0.0})
        a["n"] += 1; a["out"] += r["out"]; a["usd"] += r["cost"]
    for k, a in agents.items():
        L.append(f"| {k} | {a['n']} | {a['out']:,} | {a['usd']:.4f} |")
    usage = meta.get("usage") or {}
    if usage:
        c = session_cost(usage)
        steps_usd = sum(r["cost"] for r in rows)
        L += [f"| Session runtime ({usage.get('active_seconds', 0):.0f} s at USD {RUNTIME_PER_HOUR}/h) | | | "
              f"{c['parts']['runtime']:.4f} |",
              f"| Not itemised per step (outcome grader) | | | {max(0.0, c['total'] - c['parts']['runtime'] - steps_usd):.4f} |",
              f"| **Session total** | | **{c['tokens']['output']:,}** | **{c['total']:.4f}** |"]
    return "\n".join(L) + "\n"


def from_run(d: Path) -> tuple[dict, list[dict], dict[str, list[dict]]]:
    summ = json.loads((d / "summary.json").read_text())
    sev = [json.loads(x) for x in (d / "events.jsonl").read_text().splitlines() if x.strip()]
    threads = {}
    for f in sorted(d.glob("thread_*.jsonl")):
        evs = [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
        threads[f.stem[7:].replace("_", " ").title()] = evs
    res = json.loads((d / "resolution.json").read_text()) if (d / "resolution.json").exists() else None
    meta = {"session_id": summ.get("session_id"), "run": d.parent.name, "summary": summ, "resolution": res,
            "usage": summ.get("usage")}
    return meta, sev, threads


def from_session(sid: str, out: Path) -> tuple[dict, list[dict], dict[str, list[dict]]]:
    import anthropic
    from bda.orchestrator.run_dispute import BETA, dump, load_env
    load_env()
    client = anthropic.Anthropic()
    out.mkdir(parents=True, exist_ok=True)
    sev = [dump(e) for e in client.beta.sessions.events.list(sid, limit=1000).data]
    threads = {}
    for t in (dump(x) for x in client.beta.sessions.threads.list(sid).data):
        name = t.get("agent_name") or (t.get("agent") or {}).get("name") or t["id"]
        threads[name] = [dump(e) for e in client.beta.sessions.threads.events.list(t["id"], session_id=sid,
                                                                                   limit=1000).data]
    res = None
    for f in client.beta.files.list(scope_id=sid, betas=BETA).data:
        f = dump(f)
        if f.get("filename") == "resolution.json":
            try:
                res = json.loads(client.beta.files.download(f["id"]).read())
            except json.JSONDecodeError:
                pass
    final = dump(client.beta.sessions.retrieve(sid))
    (out / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in sev))
    meta = {"session_id": sid, "summary": {"dispute_id": (final.get("metadata") or {}).get("dispute_id"),
                                           "tenant": (final.get("metadata") or {}).get("tenant")},
            "resolution": res, "usage": final.get("usage")}
    return meta, sev, threads


def session_of(dispute_id: str, tenant: str) -> str:
    """The agents' session for a dispute filed on the live service, read with the tenant's approver key."""
    import urllib.request
    creds = json.loads((ROOT / ".frontends_credentials.json").read_text())
    key = creds["api_keys"][f"{tenant}-approver"]
    req = urllib.request.Request(f"{API}/v1/disputes/{dispute_id}",
                                 headers={"Authorization": f"Bearer {key}", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        x = json.loads(r.read())
    sid = (x.get("result") or {}).get("session_id")
    if not sid:
        sys.exit(f"{dispute_id}: no agent session yet (status {(x.get('dispute') or {}).get('status')}); try again shortly")
    return sid


API = "https://bda-api-2qhub6z6ea-el.a.run.app"


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("run_dir", nargs="?")
    g.add_argument("--session")
    g.add_argument("--dispute")
    ap.add_argument("--tenant", choices=["tenant-a", "tenant-b", "tenant-c"])
    a = ap.parse_args()
    if a.dispute:
        if not a.tenant:
            ap.error("--dispute needs --tenant")
        a.session = session_of(a.dispute, a.tenant)
        print(f"{a.dispute}: session {a.session}", flush=True)
    if a.session:
        out = ROOT / "runs" / "walkthrough" / a.session
        meta, sev, threads = from_session(a.session, out)
    else:
        out = Path(a.run_dir)
        meta, sev, threads = from_run(out)
    md = render(meta, steps(threads, thread_names(sev, *threads.values())), sev)
    (out / "walkthrough.md").write_text(md, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())

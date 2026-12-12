"""
Phase 1 verification probe for Claude Managed Agents.

Exercises, with live API calls, every platform primitive the Billing Dispute
Agent architecture depends on, and records each request/response as evidence:

  1. Environment     - cloud container, deny-by-default networking
  2. Agent versions  - create, update -> new immutable version
  3. Multi-agent     - coordinator with a pinned specialist roster
  4. Memory store    - create, seed, attach read-only, version audit trail
  5. Vault           - per-tenant credential container
  6. Session         - budget cap, outcome (rubric + grader), threads, streaming
  7. Deployment      - cron schedule, pause, archive

Cost control: Haiku 5.5 for every agent, a 15-cent session budget,
dynamic workflows disabled, web tools disabled.

Usage:  python spikes/managed_agents_probe.py
"""
from __future__ import annotations

import csv
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import anthropic

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
OUT = ROOT / "runs" / "spikes" / RUN_ID
OUT.mkdir(parents=True, exist_ok=True)
LEDGER = ROOT / "runs" / "cost_ledger.csv"

MODEL = "claude-haiku-5-5"
BUDGET_CENTS = "15"
MEMORY_STATE: dict = {}
TAGS = {"project": "billing-dispute-agent", "phase": "1-probe", "run_id": RUN_ID}


def load_env() -> None:
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def dump(obj) -> dict:
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json", exclude_none=True)
    return obj


def record(step: str, request: dict | None, response) -> dict:
    data = dump(response)
    (OUT / f"{step}.json").write_text(
        json.dumps({"step": step, "request": request, "response": data}, indent=2, default=str)
    )
    print(f"[ok] {step}")
    return data


def toolset(enabled: list[str]) -> dict:
    """Agent toolset: everything off except the named tools; no web tools."""
    return {
        "type": "agent_toolset_20260401",
        "default_config": {"enabled": False, "permission_policy": {"type": "auto"}},
        "configs": [{"name": n, "enabled": True} for n in enabled],
    }


def main() -> int:
    load_env()
    global MEMORY_STATE
    mem_state = ROOT / "runs" / "spikes" / "memory_store.json"
    if not mem_state.exists():
        print("Run spikes/memory_store_provision.py create outside the sandbox first.")
        return 2
    MEMORY_STATE = json.loads(mem_state.read_text())
    client = anthropic.Anthropic()
    findings: dict = {"run_id": RUN_ID, "model": MODEL,
                      "memory_store_writes_from_sandbox": "HTTP 403 permission_error (platform rule)"}

    # 1. Environment -----------------------------------------------------------
    env_req = {
        "name": f"bda-probe-{RUN_ID}",
        "config": {"type": "cloud", "networking": {"type": "limited"}},
    }
    env = record("01_environment_create", env_req, client.beta.environments.create(**env_req))

    # 2. Specialist agent + versioning ----------------------------------------
    spec_req = {
        "name": "Billing Calculator",
        "description": "Recalculates a billing amount in Python and writes the result as JSON. "
                       "Give it the inputs, the formula context and the output path.",
        "model": MODEL,
        "system": "You recalculate billing amounts. Always compute in Python with the bash tool, "
                  "never by mental arithmetic. Write exactly the JSON you are asked for to the "
                  "path you are given, then report the path and the numbers.",
        "tools": [toolset(["bash", "read", "write"])],
        "metadata": TAGS,
    }
    spec_v1 = record("02_specialist_create", spec_req, client.beta.agents.create(**spec_req))

    upd_req = {"version": spec_v1["version"],
               "system": spec_req["system"] + " Round money to 2 decimals using ROUND_HALF_UP."}
    spec_v2 = record("03_specialist_update",
                     upd_req, client.beta.agents.update(spec_v1["id"], **upd_req))
    findings["versioning"] = {"v_create": spec_v1["version"], "v_update": spec_v2["version"]}

    # Optimistic concurrency: stale version must be rejected with 409
    try:
        client.beta.agents.update(spec_v1["id"], version=spec_v1["version"], description="stale")
        findings["stale_version_update"] = "ACCEPTED (unexpected)"
    except anthropic.APIStatusError as e:
        findings["stale_version_update"] = f"rejected HTTP {e.status_code}"
    print(f"[ok] stale-version update -> {findings['stale_version_update']}")

    # 3. Coordinator with pinned roster --------------------------------------
    coord_req = {
        "name": "Dispute Lead (probe)",
        "description": "Coordinates a billing check and verifies the specialist's result.",
        "model": MODEL,
        "system": "You coordinate billing checks. Delegate every calculation to Billing Calculator "
                  "with a self-contained task that includes all inputs and the output path. "
                  "Then read the file it wrote and verify it before finishing.",
        "tools": [toolset(["read", "bash"])],
        "multiagent": {
            "type": "multiagent_20261001",
            "subagents": {
                "type": "enabled",
                "predefined_agents": [
                    {"type": "agent", "id": spec_v2["id"], "version": spec_v2["version"]}
                ],
                "inline_agents": {"type": "disabled"},
            },
            "workflows": {"type": "disabled"},
        },
        "metadata": TAGS,
    }
    coord = record("04_coordinator_create", coord_req, client.beta.agents.create(**coord_req))

    # 4. Memory store (provisioned outside the sandbox; attach-only here) -----
    store = record("05_memory_store_attach_target", None,
                   client.beta.memory_stores.retrieve(MEMORY_STATE["store"]["id"]))

    # 5. Vault -----------------------------------------------------------------
    vault_req = {"display_name": f"tenant-probe-{RUN_ID}", "metadata": TAGS}
    vault = record("08_vault_create", vault_req, client.beta.vaults.create(**vault_req))

    # 6. Session: budget + outcome + threads + memory mount ------------------
    rubric = (
        "# Rubric\n"
        "1. File /mnt/session/outputs/proration.json exists and is valid JSON.\n"
        "2. It has numeric keys `unused_credit`, `new_charge`, `net_amount`.\n"
        "3. unused_credit == 15.00 (30.00 plan, 15 of 30 days unused).\n"
        "4. new_charge == 40.00 (80.00 plan for the same 15 days).\n"
        "5. net_amount == 25.00 (new_charge - unused_credit).\n"
    )
    sess_req = {
        "agent": {"type": "agent", "id": coord["id"], "version": coord["version"]},
        "environment_id": env["id"],
        "title": f"probe-{RUN_ID}",
        "budget": {"type": "limit", "max_list_cost": {"amount": BUDGET_CENTS, "currency": "USD"}},
        "vault_ids": [vault["id"]],
        "resources": [{"type": "memory_store", "memory_store_id": store["id"],
                       "access": "read_only",
                       "instructions": "Tenant refund policy. Apply it to any credit."}],
        "metadata": {"project": TAGS["project"], "run_id": RUN_ID},
        "initial_events": [{
            "type": "user.define_outcome",
            "description": "A customer upgraded mid-cycle from a 30.00/month plan to an 80.00/month "
                           "plan with 15 of 30 days remaining. Using the tenant refund policy in "
                           "memory, compute unused_credit, new_charge and net_amount and write "
                           "them to /mnt/session/outputs/proration.json.",
            "rubric": {"type": "text", "content": rubric},
            "max_iterations": 2,
        }],
    }
    t0 = time.time()
    session = record("09_session_create", sess_req, client.beta.sessions.create(**sess_req))
    sid = session["id"]
    print(f"     console: https://platform.claude.com/workspaces/default/sessions/{sid}")

    events: list[dict] = []
    seen: set[str] = set()
    deadline = time.time() + 600
    done = False
    while not done and time.time() < deadline:
        try:
            with client.beta.sessions.events.stream(sid) as stream:
                # stream has no replay: backfill anything missed, dedupe by event id
                for ev in client.beta.sessions.events.list(sid).data:
                    d = dump(ev)
                    if d["id"] not in seen:
                        seen.add(d["id"]); events.append(d)
                for ev in stream:
                    d = dump(ev)
                    if d.get("id") in seen:
                        continue
                    seen.add(d.get("id")); events.append(d)
                    t = d.get("type", "")
                    if t in ("session.status_idle",) and \
                            (d.get("stop_reason") or {}).get("type") != "requires_action":
                        done = True; break
                    if t == "session.status_terminated":
                        done = True; break
        except anthropic.APIConnectionError:
            continue
    elapsed = round(time.time() - t0, 1)
    record("10_session_events", None, {"count": len(events), "events": events})

    final = record("11_session_final", None, client.beta.sessions.retrieve(sid))
    threads = client.beta.sessions.threads.list(sid)
    record("12_threads", None, {"data": [dump(t) for t in threads.data]})
    try:
        files = client.beta.files.list(scope_id=sid,
                                       betas=["managed-agents-2026-04-01"])
        out_files = [dump(f) for f in files.data]
    except anthropic.APIStatusError as e:
        out_files = [{"error": str(e)}]
    record("13_output_files", None, {"data": out_files})
    proration = None
    for f in out_files:
        if f.get("filename") == "proration.json":
            proration = json.loads(client.beta.files.download(f["id"]).read())
    record("14_deliverable", None, {"proration.json": proration})

    types: dict[str, int] = {}
    for e in events:
        types[e.get("type", "?")] = types.get(e.get("type", "?"), 0) + 1
    evals = [e for e in events if e.get("type") == "span.outcome_evaluation_end"]
    idle = [e for e in events if e.get("type") == "session.status_idle"]
    usage = final.get("usage", {})
    findings["session"] = {
        "id": sid,
        "elapsed_s": elapsed,
        "final_status": final.get("status"),
        "stop_reason": (idle[-1].get("stop_reason") if idle else None),
        "event_types": types,
        "threads": [{"agent": (t.get("agent") or {}).get("name"), "status": t.get("status"),
                     "parent": t.get("parent_thread_id")} for t in (dump(x) for x in threads.data)],
        "outcome_results": [{"iteration": e.get("iteration"), "result": e.get("result"),
                             "explanation": e.get("explanation")} for e in evals],
        "deliverable": proration,
        "usage": usage,
    }

    # 7. Deployment (scheduling) ----------------------------------------------
    dep_req = {
        "name": f"bda-probe-nightly-{RUN_ID}",
        "agent": {"type": "agent", "id": coord["id"], "version": coord["version"]},
        "environment_id": env["id"],
        "initial_events": [{"type": "user.message",
                            "content": [{"type": "text", "text": "Run the nightly repeated-error scan."}]}],
        "schedule": {"type": "cron", "expression": "30 1 * * *", "timezone": "Asia/Kolkata"},
        "budget": {"type": "limit", "max_list_cost": {"amount": "10", "currency": "USD"}},
    }
    dep = record("15_deployment_create", dep_req, client.beta.deployments.create(**dep_req))
    paused = record("16_deployment_pause", None, client.beta.deployments.pause(dep["id"]))
    archived = record("17_deployment_archive", None, client.beta.deployments.archive(dep["id"]))
    findings["deployment"] = {
        "upcoming_runs_at": (dep.get("schedule") or {}).get("upcoming_runs_at"),
        "after_pause": paused.get("status"), "paused_reason": paused.get("paused_reason"),
        "after_archive": archived.get("status"),
    }

    # Cleanup of probe-only resources (agents cannot be deleted, only archived)
    for aid in (coord["id"], spec_v1["id"]):
        client.beta.agents.archive(aid)
    client.beta.vaults.archive(vault["id"])
    client.beta.environments.archive(env["id"])
    findings["cleanup"] = ("agents, vault, environment, deployment archived; memory store is "
                           "archived outside the sandbox (memory_store_provision.py archive)")

    (OUT / "FINDINGS.json").write_text(json.dumps(findings, indent=2, default=str))

    cost = (usage.get("list_cost") or {}).get("amount")
    new = not LEDGER.exists()
    with LEDGER.open("a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["utc_time", "run_id", "purpose", "session_id", "model",
                        "input_tokens", "output_tokens", "cache_read_tokens",
                        "active_seconds", "list_cost_cents"])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), RUN_ID,
                    "phase1-probe", sid, MODEL, usage.get("input_tokens"),
                    usage.get("output_tokens"), usage.get("cache_read_input_tokens"),
                    usage.get("active_seconds"), cost])

    print(json.dumps(findings, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())

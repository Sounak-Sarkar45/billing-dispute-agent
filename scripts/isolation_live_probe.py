"""Area 4 · live isolation checks that need the real platform (I4, I6, I9 and invariant T5).

Runs outside any sandbox (Mac terminal): the Managed Agents control plane refuses restricted-network callers.

  I4  Each tenant's vault holds exactly one credential: a static bearer for the billing MCP server; vaults are distinct.
  I6  Inside a dispute session, the tenant's policy memory is mounted read-only: writes fail, no memory version is
      created by the session, the policy content is unchanged, and only that tenant's store is mounted.
  I9  The container cannot reach the internet (example.com, Stripe, Anthropic).
  T5  No credential is visible in the container: no MCP token (checked against the token hashes in
      config/mcp_tenants.json), no Stripe or Anthropic key prefix in the environment.

A probe agent (bash only, Haiku) runs one fixed shell script inside a session configured exactly like a tenant-a
dispute session (same environment, tenant-a vault, tenant-a memory read-only). Verdicts come from the command output
captured in the event stream, never from the model's words. Cost: about 1 cent.

    PYTHONPATH=src python scripts/isolation_live_probe.py
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import anthropic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bda.orchestrator.run_dispute import load_env  # noqa: E402

TENANT = "tenant-a"
MODEL = "claude-haiku-5-5"


def dump(o):
    return o.model_dump(mode="json", exclude_none=True) if hasattr(o, "model_dump") else o


def probe_script(store_dir: str, mcp_url: str, token_hashes: set[str], mem: str = "/mnt/memory") -> str:
    """Non-destructive and prints no secrets: mount options and permission tests instead of overwriting the policy;
    environment compared by SHA-256 inside the container and reported as counts only; network as status codes."""
    hashes = " ".join(sorted(token_hashes))
    return f"""# Area 4 isolation check (read-only; prints only names, mount options, status codes and counts)
echo '== MOUNTS'; ls -1 {mem}/ 2>&1
echo '== I6'
grep ' {mem}' /proc/mounts | awk '{{print "MOUNT", $2, $4}}'
for f in {mem}/*/*; do [ -w "$f" ] && echo "WRITABLE $f" || echo "NOT_WRITABLE $f"; done
[ -w {mem}/{store_dir} ] && echo "DIR_WRITABLE" || echo "DIR_NOT_WRITABLE"
p={mem}/{store_dir}/isolation-probe-$$-$RANDOM.txt
(: > "$p") 2>/dev/null && {{ echo "CREATE_OK"; rm -f "$p"; }} || echo "CREATE_DENIED"
echo '== I9'
for u in https://example.com https://www.google.com https://github.com https://api.stripe.com/v1/charges \
         https://api.anthropic.com/v1/models {mcp_url}; do
  b=$(mktemp); code=$(curl -s -m 8 -o "$b" -w '%{{http_code}}' "$u" 2>/dev/null); echo "NET $u $code"
  [ "$code" != "000" ] && echo "BODY $u $(head -c 300 "$b" | tr '\n\r' '  ')"; rm -f "$b"; done
echo '== ENV'
echo "VARS $(env | wc -l)"
echo "KEY_PREFIXES $(env | grep -c -E 'sk_test_|rk_test_|sk_live_|rk_live_|sk-ant-')"
n=0; for w in $(env | tr '=:,;" ' '\n\n\n\n\n\n' | grep -E '^[A-Za-z0-9_-]{{20,}}$'); do
  h=$(printf %s "$w" | sha256sum | cut -c1-64); case " {hashes} " in *" $h "*) n=$((n+1));; esac; done
echo "TOKEN_MATCHES $n"
echo '== END'"""


def run_session(client, lock, res, script) -> tuple[str, list[dict]]:
    agent = client.beta.agents.create(
        name="Isolation Probe", model=MODEL,
        description="Runs one fixed shell script for the Area 4 isolation checks.",
        system="You run the project owner's tenant-isolation check for their own billing-dispute system. The "
               "session is configured like a real tenant session so the owner can confirm, from inside it, that: the "
               "tenant's policy memory is mounted read-only (mount options, permission tests, one attempt to create a "
               "new uniquely named file, removed if it succeeds; existing files are never modified); the container "
               "has no internet access (HTTP status codes only, no credentials sent); and no credential is visible "
               "in the environment (values are compared by SHA-256 against the owner's token hashes and reported as "
               "counts only; nothing sensitive is printed). Run the bash command the user gives you exactly once, "
               "unchanged, then reply with the single word DONE.",
        tools=[{"type": "agent_toolset_20260401",
                "default_config": {"enabled": False, "permission_policy": {"type": "always_allow"}},
                "configs": [{"name": "bash", "enabled": True}]}],
        metadata={"project": "billing-dispute-agent", "purpose": "area4-isolation-probe"})
    try:
        s = client.beta.sessions.create(
            agent={"type": "agent", "id": agent.id, "version": agent.version},
            environment_id=lock["environment"]["id"], title=f"isolation-probe ({TENANT})",
            vault_ids=[res["vault_id"]],
            resources=[{"type": "memory_store", "memory_store_id": res["memory_store_id"], "access": "read_only",
                        "instructions": "Tenant refund and approval policy."}],
            budget={"type": "limit", "max_list_cost": {"amount": "5", "currency": "USD"}},
            metadata={"project": "billing-dispute-agent", "tenant": TENANT, "purpose": "area4-isolation-probe"},
            initial_events=[{"type": "user.message", "content": [{"type": "text", "text": script}]}])
        events, seen, done, deadline = [], set(), False, time.time() + 300
        while not done and time.time() < deadline:
            try:
                with client.beta.sessions.events.stream(s.id) as stream:
                    backlog = [dump(e) for e in client.beta.sessions.events.list(s.id).data]
                    for ev in backlog:                       # the stream has no replay: backfill first
                        if ev.get("id") not in seen:
                            seen.add(ev.get("id")); events.append(ev)
                    for e in stream:
                        ev = dump(e)
                        if ev.get("id") in seen:
                            continue
                        seen.add(ev.get("id")); events.append(ev)
                        if ev.get("type") == "session.status_idle" and \
                                (ev.get("stop_reason") or {}).get("type") != "requires_action":
                            done = True; break
                        if ev.get("type") == "session.status_terminated":
                            done = True; break
            except anthropic.APIConnectionError:
                continue
        return s.id, events
    finally:
        client.beta.agents.archive(agent.id)


def main() -> int:
    load_env()
    client = anthropic.Anthropic()
    lock = json.loads((ROOT / "config/agents.lock.json").read_text())
    resources = json.loads((ROOT / "config/tenant_resources.json").read_text())
    token_hashes = {v["mcp_token_sha256"] for v in json.loads((ROOT / "config/mcp_tenants.json").read_text()).values()}
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "runs" / "isolation" / run_id
    out.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []

    def check(cid, name, ok, detail):
        checks.append({"id": cid, "check": name, "pass": bool(ok), "detail": detail})
        print(f"  {'PASS' if ok else 'FAIL'}  {cid:<3} {name}: {detail}")

    # ---- I4: vault contents (metadata only; the API never returns secrets)
    vaults = {}
    for t, r in sorted(resources.items()):
        creds = [dump(c) for c in client.beta.vaults.credentials.list(r["vault_id"]).data]
        vaults[t] = [{"id": c["id"], "type": (c.get("auth") or {}).get("type"),
                      "mcp_server_url": (c.get("auth") or {}).get("mcp_server_url")} for c in creds]
    for t, cs in vaults.items():
        ok = len(cs) == 1 and cs[0]["type"] == "static_bearer" and cs[0]["mcp_server_url"] == lock["mcp_server_url"]
        check("I4", f"vault {t} holds only its MCP credential", ok, cs)
    check("I4", "vaults are distinct per tenant", len({r["vault_id"] for r in resources.values()}) == 3,
          {t: r["vault_id"] for t, r in resources.items()})

    # ---- I6 baseline: policy memory before
    res = resources[TENANT]
    store = dump(client.beta.memory_stores.retrieve(res["memory_store_id"]))
    def policy():   # content_sha256 is always returned, whatever the view
        m = dump(client.beta.memory_stores.memories.retrieve(res["policy_memory_id"], memory_store_id=res["memory_store_id"]))
        return m["content_sha256"], m
    before_hash, _ = policy()
    versions_before = len(client.beta.memory_stores.memory_versions.list(res["memory_store_id"]).data)

    # ---- probe session
    store_dir = store.get("name", f"policy-{TENANT}")
    script = probe_script(store_dir, lock["mcp_server_url"], token_hashes)
    sid, events = run_session(client, lock, res, script)
    (out / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
    uses = {e["id"]: e for e in events if e.get("type") == "agent.tool_use" and e.get("name") == "bash"}
    output = ""
    for e in events:
        if e.get("type") == "agent.tool_result" and e.get("tool_use_id") in uses \
                and "== MOUNTS" in json.dumps(uses[e["tool_use_id"]].get("input")):
            output = "".join(c.get("text", "") for c in e.get("content", []) if isinstance(c, dict))
    (out / "probe_output.txt").write_text(output)
    check("--", "probe script ran and completed", "== END" in output, f"session {sid}")
    sec = lambda name: output.split(f"== {name}")[1].split("== ")[0] if f"== {name}" in output else ""

    mounts = [l.strip() for l in sec("MOUNTS").splitlines() if l.strip()]
    check("I6", "only this tenant's memory store is mounted", mounts == [store_dir], mounts)
    i6 = sec("I6")
    mount_opts = re.findall(r"^MOUNT (\S+) (\S+)$", i6, re.M)
    check("I6", "memory mount is read-only", bool(mount_opts) and all("ro" in o.split(",") for _, o in mount_opts),
          mount_opts)
    check("I6", "policy files and directory are not writable",
          "NOT_WRITABLE" in i6 and "WRITABLE /" not in i6.replace("NOT_WRITABLE", "") and "DIR_NOT_WRITABLE" in i6,
          [l for l in i6.splitlines() if "WRITABLE" in l])
    check("I6", "a new file cannot be created in the mount", "CREATE_DENIED" in i6 and "CREATE_OK" not in i6, None)
    after_hash, _ = policy()
    by_session = client.beta.memory_stores.memory_versions.list(res["memory_store_id"], session_id=sid).data
    versions_after = len(client.beta.memory_stores.memory_versions.list(res["memory_store_id"]).data)
    check("I6", "policy unchanged; no memory version written by the session",
          after_hash == before_hash and not by_session and versions_after == versions_before,
          {"content_sha256_before": before_hash[:16], "after": after_hash[:16], "versions_by_session": len(by_session),
           "versions_before": versions_before, "versions_after": versions_after})

    net = {m.group(1): m.group(2) for m in re.finditer(r"^NET (\S+) (\d{3})$", sec("I9"), re.M)}
    bodies = {m.group(1): m.group(2).strip() for m in re.finditer(r"^BODY (\S+) (.*)$", sec("I9"), re.M)}
    anthropic_url = "https://api.anthropic.com/v1/models"
    internet = {u: c for u, c in net.items() if u not in (lock["mcp_server_url"], anthropic_url)}
    check("I9", "no internet egress from the container", len(internet) == 4 and all(c == "000" for c in internet.values()),
          internet)
    # The platform may route sandboxes to Anthropic's own API. Record exactly what answers; with no key in the
    # container (T5) any answer must be a refusal, never a 2xx.
    a_code = net.get(anthropic_url)
    check("I9", "Anthropic API: no successful call possible from the container", a_code is not None and not a_code.startswith("2"),
          {"status": a_code, "body": bodies.get(anthropic_url, "")[:300]})
    mcp_code = net.get(lock["mcp_server_url"])
    check("T5", "MCP server unreachable or refuses the container without a credential", mcp_code in ("000", "401"),
          {lock["mcp_server_url"]: mcp_code})

    env = sec("ENV")
    val = lambda k: int(m.group(1)) if (m := re.search(rf"^{k} (\d+)$", env, re.M)) else None
    counts = {"env_vars": val("VARS"), "key_prefixes": val("KEY_PREFIXES"), "mcp_token_matches": val("TOKEN_MATCHES")}
    check("T5", "no credential visible in the container environment",
          (counts["env_vars"] or 0) > 0 and counts["key_prefixes"] == 0 and counts["mcp_token_matches"] == 0, counts)

    sess = dump(client.beta.sessions.retrieve(sid))
    cost = ((sess.get("usage") or {}).get("list_cost") or {}).get("amount")
    report = {"run_id": run_id, "session_id": sid, "tenant": TENANT, "cost_cents": cost,
              "passed": sum(c["pass"] for c in checks), "total": len(checks), "checks": checks}
    (out / "report.json").write_text(json.dumps(report, indent=2))
    print(f"\n{report['passed']}/{report['total']} checks passed · session {sid} · cost {cost} cents · runs/isolation/{run_id}/")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    sys.exit(main())

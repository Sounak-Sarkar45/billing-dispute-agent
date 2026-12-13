"""Create or update the environment and the four agents; record ids and versions.

Idempotent: a spec whose content hash is unchanged is left alone; a changed spec
is updated (new immutable version). The lead's roster always pins the
specialists' current versions. State: config/agents.lock.json (ids only).

    MCP_SERVER_URL=https://.../mcp python scripts/provision_agents.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import anthropic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bda.agents import definitions as D  # noqa: E402

LOCK = ROOT / "config" / "agents.lock.json"


def load_env() -> None:
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def h(spec: dict) -> str:
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]


def upsert(client, lock: dict, key: str, spec: dict) -> dict:
    cur = lock.get(key)
    if cur and cur["spec_hash"] == h(spec):
        print(f"  {key}: unchanged (v{cur['version']})"); return cur
    if cur:
        a = client.beta.agents.update(cur["id"], version=cur["version"], **spec)
        print(f"  {key}: updated v{cur['version']} -> v{a.version}")
    else:
        a = client.beta.agents.create(**spec)
        print(f"  {key}: created {a.id} v{a.version}")
    lock[key] = {"id": a.id, "version": a.version, "name": spec["name"], "spec_hash": h(spec)}
    return lock[key]


def main() -> int:
    load_env()
    prior = json.loads(LOCK.read_text()) if LOCK.exists() else {}
    url = os.environ.get("MCP_SERVER_URL") or prior.get("mcp_server_url")
    if not url:
        print("Set MCP_SERVER_URL"); return 2
    client = anthropic.Anthropic()
    lock = json.loads(LOCK.read_text()) if LOCK.exists() else {}
    lock["mcp_server_url"] = url

    env_spec = D.environment_spec("bda-disputes")
    if lock.get("environment", {}).get("spec_hash") != h(env_spec):
        if lock.get("environment"):
            client.beta.environments.archive(lock["environment"]["id"])
        env = client.beta.environments.create(**env_spec)
        lock["environment"] = {"id": env.id, "spec_hash": h(env_spec)}
        print(f"  environment: created {env.id}")
    else:
        print(f"  environment: unchanged {lock['environment']['id']}")

    roster = []
    for key, fn in (("evidence_collector", D.evidence_collector), ("billing_analyst", D.billing_analyst),
                    ("resolution_planner", D.resolution_planner)):
        a = upsert(client, lock, key, fn(url))
        roster.append({"type": "agent", "id": a["id"], "version": a["version"]})
    upsert(client, lock, "lead", D.dispute_lead(url, roster))
    lock["model"] = D.BUILD_MODEL
    LOCK.write_text(json.dumps(lock, indent=2) + "\n")
    print(f"wrote {LOCK.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

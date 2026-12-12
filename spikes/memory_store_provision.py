"""
Memory-store control-plane probe. Run OUTSIDE any agent sandbox (your Mac
terminal now; the Cloud Run backend in production).

Anthropic rejects memory-store writes from sandboxes with restricted network
access (HTTP 403 permission_error), so tenant memory stores are provisioned by
the backend control plane, never from inside an agent container.

  python spikes/memory_store_provision.py create    # create + seed + version audit
  python spikes/memory_store_provision.py archive   # archive the probe store

Writes evidence to runs/spikes/memory_store.json (no secrets).
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "runs" / "spikes" / "memory_store.json"


def load_env() -> None:
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def dump(o):
    return o.model_dump(mode="json", exclude_none=True) if hasattr(o, "model_dump") else o


def create(client: anthropic.Anthropic) -> None:
    store = client.beta.memory_stores.create(
        name="tenant-probe-policy",
        description="Refund policy for the probe tenant. Read before deciding any credit.",
    )
    mem = client.beta.memory_stores.memories.create(
        store.id,
        path="/refund_policy.md",
        content="Proration is daily: amount * remaining_days / days_in_period. "
                "Credits above USD 50.00 require human approval.",
    )
    versions = client.beta.memory_stores.memory_versions.list(store.id, memory_id=mem.id)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "store": dump(store),
        "memory": {k: v for k, v in dump(mem).items() if k != "content"},
        "versions": [dump(v) for v in versions.data],
    }, indent=2, default=str))
    print(f"OK memory store {store.id} with memory {mem.id}; "
          f"{len(versions.data)} version(s). Evidence: {STATE.relative_to(ROOT)}")


def archive(client: anthropic.Anthropic) -> None:
    sid = json.loads(STATE.read_text())["store"]["id"]
    client.beta.memory_stores.archive(sid)
    print(f"OK archived memory store {sid}")


if __name__ == "__main__":
    load_env()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "create"
    {"create": create, "archive": archive}[cmd](anthropic.Anthropic())

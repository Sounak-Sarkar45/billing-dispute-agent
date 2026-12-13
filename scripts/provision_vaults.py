"""One vault per tenant, holding only that tenant's MCP bearer token for the MCP server URL.

Reads plain tokens from .mcp_tokens.json (git-ignored) and the URL from
config/agents.lock.json. Records vault and credential ids (never tokens) in
config/tenant_resources.json. Re-running replaces a tenant's credential only
when the MCP URL changed or --rotate is given (old credential archived, secret purged).

    python scripts/provision_vaults.py [--rotate]
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import anthropic

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "config" / "tenant_resources.json"


def load_env() -> None:
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def main() -> int:
    load_env()
    rotate = "--rotate" in sys.argv
    url = json.loads((ROOT / "config/agents.lock.json").read_text())["mcp_server_url"]
    tokens = json.loads((ROOT / ".mcp_tokens.json").read_text())
    res = json.loads(RES.read_text()) if RES.exists() else {}
    client = anthropic.Anthropic()
    for tenant, token in sorted(tokens.items()):
        r = res.setdefault(tenant, {})
        if "vault_id" not in r:
            v = client.beta.vaults.create(display_name=f"bda-{tenant}",
                                          metadata={"project": "billing-dispute-agent", "tenant": tenant})
            r["vault_id"] = v.id
            print(f"{tenant}: vault {v.id} created")
        if r.get("mcp_credential_id") and r.get("mcp_server_url") == url and not rotate:
            print(f"{tenant}: credential unchanged"); continue
        if r.get("mcp_credential_id"):
            client.beta.vaults.credentials.archive(r["mcp_credential_id"], vault_id=r["vault_id"])
            print(f"{tenant}: old credential archived")
        c = client.beta.vaults.credentials.create(
            r["vault_id"], display_name=f"billing-mcp ({tenant})",
            auth={"type": "static_bearer", "mcp_server_url": url, "token": token})
        r.update(mcp_credential_id=c.id, mcp_server_url=url)
        print(f"{tenant}: credential {c.id} -> {url}")
    RES.write_text(json.dumps(res, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

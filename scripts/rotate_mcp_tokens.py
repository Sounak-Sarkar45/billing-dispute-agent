"""Generate a fresh 256-bit MCP bearer token per tenant.

Writes only SHA-256 hashes to config/mcp_tenants.json (committed, baked into the
MCP server image). Plain tokens go to .mcp_tokens.json (git-ignored) and are
used once, to create each tenant's vault credential.
"""
import hashlib, json, secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
tenants = sorted(json.loads((ROOT / "data/synthetic/policies.json").read_text()))
plain = {t: secrets.token_urlsafe(32) for t in tenants}
(ROOT / ".mcp_tokens.json").write_text(json.dumps(plain, indent=2))
(ROOT / ".mcp_tokens.json").chmod(0o600)
(ROOT / "config/mcp_tenants.json").write_text(json.dumps(
    {t: {"mcp_token_sha256": hashlib.sha256(v.encode()).hexdigest()} for t, v in plain.items()}, indent=2) + "\n")
print("rotated tokens for", ", ".join(tenants))

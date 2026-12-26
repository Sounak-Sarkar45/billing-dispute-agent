"""Provision the hosted database (Neon) for the front ends. Run on the Mac; idempotent; prints no secrets.

Reads NEON_DATABASE_URL (owner) and FRESHDESK_DOMAIN / SLACK_APPROVALS_CHANNEL / SLACK_APPROVER_IDS from .env.
  1. Migrates the schema (roles, tables, row-level security, lookup functions).
  2. Gives the application role a fresh password and writes BDA_DATABASE_URL (application role) to .env.
  3. Registers the three tenants, their approval limits (enforced by the database, Area 6) and settings
     (helpdesk, Slack channel, daily limit).
  4. Creates per tenant: a REST caller key and an approver key, and two desk accounts (approver, support).
     The plain values are written once to .frontends_credentials.json (git-ignored); the database stores
     only SHA-256 of keys and scrypt hashes of passwords. Existing keys and accounts are kept.
  5. Creates each tenant's widget signing key for its demo host page: the public key goes to the database, the
     private key to .env (DEMO_WIDGET_KEY_TENANT_{A,B,C}), as a tenant's own backend would hold it.
  6. Writes BDA_SERVER_SECRET to .env if missing.
  7. Registers Slack approvers from SLACK_APPROVER_IDS ("tenant-a:U123,tenant-b:U123,...") when set.

    PYTHONPATH=src python scripts/provision_api.py
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import sys
import urllib.parse
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bda.api import auth  # noqa: E402
from bda.decisions.store import PgStore  # noqa: E402
from bda.engine import load_policies  # noqa: E402

ENV = ROOT / ".env"
CREDS = ROOT / ".frontends_credentials.json"
POL = load_policies(ROOT / "data" / "synthetic")       # approval limits for the database guard (Area 6)
TENANTS = {"tenant-a": ("Seatwise", "seatwise"), "tenant-b": ("Callgrid", "callgrid"), "tenant-c": ("Annualis", "annualis")}


def read_env() -> dict:
    out = {}
    for line in ENV.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def set_env(key: str, value: str) -> None:
    lines = ENV.read_text().splitlines()
    for i, line in enumerate(lines):
        if line.startswith(f"{key}="):
            lines[i] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    ENV.write_text("\n".join(lines) + "\n")


def app_dsn(owner: str, password: str) -> str:
    u = urllib.parse.urlsplit(owner)
    host = u.hostname + (f":{u.port}" if u.port else "")
    return urllib.parse.urlunsplit((u.scheme, f"bda_app:{urllib.parse.quote(password, safe='')}@{host}", u.path,
                                    u.query, ""))


def main() -> int:
    env = read_env()
    owner = env.get("NEON_DATABASE_URL", "")
    if not owner.startswith(("postgresql://", "postgres://")):
        print("NEON_DATABASE_URL is missing or not a postgresql:// connection string in .env")
        return 1
    creds = json.loads(CREDS.read_text()) if CREDS.exists() else {"api_keys": {}, "desk_accounts": {}}

    # 1-2 schema and application role
    password = secrets.token_urlsafe(24)
    PgStore.migrate(owner, app_password=password)
    set_env("BDA_DATABASE_URL", app_dsn(owner, password))
    print("schema migrated; application role password rotated; BDA_DATABASE_URL written to .env")

    with psycopg.connect(owner, autocommit=True) as c:
        c.execute("SET ROLE bda_owner")          # the owner of the tables; row-level security still applies
        for t, (name, _) in TENANTS.items():
            c.execute("SELECT set_config('app.tenant_id', %s, false)", (t,))
            c.execute("INSERT INTO tenants VALUES (%s,%s,'active',%s) ON CONFLICT (tenant_id) DO UPDATE SET "
                      "approval_limit_minor = excluded.approval_limit_minor", (t, name, POL[t]["approval_limit_minor"]))
            c.execute("INSERT INTO tenant_settings (tenant_id, freshdesk_domain, freshdesk_key_ref, slack_channel) "
                      "VALUES (%s,%s,%s,%s) ON CONFLICT (tenant_id) DO UPDATE SET freshdesk_domain=excluded.freshdesk_domain, "
                      "freshdesk_key_ref=excluded.freshdesk_key_ref, slack_channel=excluded.slack_channel",
                      (t, env.get("FRESHDESK_DOMAIN") or None, "fd_main" if env.get("FRESHDESK_DOMAIN") else None,
                       env.get("SLACK_APPROVALS_CHANNEL") or None))
        print("tenants and settings:", ", ".join(TENANTS),
              "| helpdesk:", env.get("FRESHDESK_DOMAIN") or "not set", "| Slack channel:", "set" if env.get("SLACK_APPROVALS_CHANNEL") else "not set")

        # 4 keys and desk accounts (create only what is missing)
        for t, (name, slug) in TENANTS.items():
            for role in ("caller", "approver"):
                label = f"{t}-{role}"
                if label not in creds["api_keys"]:
                    k = f"bda_{slug}_{role}_" + secrets.token_urlsafe(24)
                    c.execute("INSERT INTO api_keys (key_sha256, tenant_id, role, label) VALUES (%s,%s,%s,%s)",
                              (hashlib.sha256(k.encode()).hexdigest(), t, role, label))
                    creds["api_keys"][label] = k
            for role, who in (("approver", "ops"), ("caller", "support")):
                email = f"{who}@{slug}.demo"
                if email not in creds["desk_accounts"]:
                    pw = secrets.token_urlsafe(12)
                    c.execute("INSERT INTO console_users VALUES (%s,%s,%s,%s,%s,now()) ON CONFLICT (email) DO UPDATE "
                              "SET password_hash=excluded.password_hash",
                              (email, t, role, auth.hash_password(pw), f"{name} {who}"))
                    creds["desk_accounts"][email] = {"tenant": t, "role": role, "password": pw}
        CREDS.write_text(json.dumps(creds, indent=2) + "\n")
        os.chmod(CREDS, 0o600)
        print(f"API keys: {len(creds['api_keys'])}, desk accounts: {len(creds['desk_accounts'])} -> {CREDS.name} (git-ignored)")

        # 5 widget keys for the demo host pages (one per tenant)
        for t, (_, slug) in TENANTS.items():
            var = f"DEMO_WIDGET_KEY_TENANT_{t[-1].upper()}"
            if not env.get(var):
                priv, pub = auth.new_widget_keypair()
                kid = f"wk_{slug}_" + secrets.token_hex(4)
                c.execute("INSERT INTO widget_keys (key_id, tenant_id, public_key) VALUES (%s,%s,%s)", (kid, t, pub))
                set_env(var, f"{kid}:{priv}")
                print(f"widget key {kid} ({t}): public key stored, private key in .env")
            else:
                print(f"widget key ({t}): kept")

        # 7 Slack approvers
        for pair in filter(None, (env.get("SLACK_APPROVER_IDS") or "").split(",")):
            t, uid = pair.strip().split(":", 1)
            c.execute("SELECT set_config('app.tenant_id', %s, false)", (t,))
            c.execute("INSERT INTO slack_approvers VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", (t, uid, f"{t} approver"))
            print(f"Slack approver registered for {t}")

    if not env.get("BDA_SERVER_SECRET"):
        set_env("BDA_SERVER_SECRET", secrets.token_urlsafe(48))
        print("BDA_SERVER_SECRET written to .env")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Run the full service locally for UI work, at zero cost.

Local PostgreSQL (scripts/test_postgres.sh), the JSON billing dataset, dry-run credits, and the agent step replayed
from the recorded 13 Dec evaluation sessions (same as tests/test_frontends.py). Slack, Freshdesk and webhooks are
off. Seeds a desk login for tenant-a (approver) and a demo widget key.

    source scripts/test_postgres.sh start && PYTHONPATH=src python scripts/local_frontends.py   # http://127.0.0.1:8090
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from bda.api import auth  # noqa: E402
from bda.api.app import Settings  # noqa: E402
from bda.api.wiring import build  # noqa: E402
from bda.decisions.service import DryRunWriter  # noqa: E402
from bda.decisions.store import PgStore  # noqa: E402
from test_frontends import POL, SRC, replay  # noqa: E402  (recorded real agent sessions)

base = os.environ["BDA_TEST_PG_DSN"]
with psycopg.connect(base, autocommit=True) as c:
    c.execute("DROP DATABASE IF EXISTS bda_local WITH (FORCE)")
    c.execute("CREATE DATABASE bda_local")
owner = base.replace("dbname=postgres", "dbname=bda_local")
PgStore.migrate(owner)
priv, pub = auth.new_widget_keypair()
with psycopg.connect(owner, autocommit=True) as c:
    for t, n in [("tenant-a", "Seatwise"), ("tenant-b", "Callgrid"), ("tenant-c", "Annualis")]:
        c.execute("INSERT INTO tenants VALUES (%s,%s,'active',%s)", (t, n, POL[t]["approval_limit_minor"]))
    c.execute("INSERT INTO console_users VALUES ('ops@seatwise.test','tenant-a','approver',%s,'Asha Rao',now())",
              (auth.hash_password("local-demo"),))
    c.execute("INSERT INTO widget_keys (key_id, tenant_id, public_key) VALUES ('wk_local','tenant-a',%s)", (pub,))
    c.execute("INSERT INTO tenant_settings (tenant_id) VALUES ('tenant-a')")
store = PgStore(owner.replace("user=postgres", "user=bda_app"))
svc = build(store, SRC, {t: DryRunWriter() for t in POL},
            Settings(server_secret="local-" + "x" * 32, secure_cookies=False,
                     demo_widget_keys={"tenant-a": ("wk_local", priv)}), replay)
print("console: http://127.0.0.1:8090/console/  (ops@seatwise.test / local-demo)")
print("widget demo: http://127.0.0.1:8090/demo/tenant-a")
uvicorn.run(svc.app, host="127.0.0.1", port=8090, log_level="warning")

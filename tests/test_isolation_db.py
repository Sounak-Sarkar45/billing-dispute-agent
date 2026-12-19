"""Area 4 · database tenant isolation (Tenancy T7; isolation test I7, I8).

Every query here deliberately omits a tenant filter, or names another tenant's row: only PostgreSQL row-level
security stands between the application role and the other tenant's data. Runs against a real PostgreSQL
(`source scripts/test_postgres.sh start`); skipped otherwise.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from bda.decisions.service import DecisionService, DryRunWriter, PolicyViolation
from bda.decisions.store import PgStore
from bda.engine import JsonBillingSource, load_policies

DATA = Path(__file__).resolve().parents[1] / "data" / "synthetic"
POL = load_policies(DATA)
SRC = {t: JsonBillingSource(DATA, t, POL[t]) for t in POL}
INPUTS = {x["dispute_id"]: x for x in json.loads((DATA / "disputes/test_set.json").read_text())}
GOLD = {g["dispute_id"]: g for g in json.loads((DATA / "gold/test_set_gold.json").read_text())}
PASS = {"pass": True, "reasons": []}
TABLES = ["tenants", "disputes", "decisions", "approvals", "credits", "alerts"]


def _record(svc, did):
    d = INPUTS[did]
    return svc.record(SRC[d["tenant"]], d, {"invoice_id": d["invoice"], "decision": GOLD[did]["decision"]}, PASS, "sesn")


@pytest.fixture
def world(pg):
    """One database with decisions, approvals, credits and an alert for all three tenants."""
    import psycopg
    owner, app = pg.database()
    store = PgStore(app)
    pg.stores.append(store)
    svc = DecisionService(store, {t: DryRunWriter() for t in POL})
    for did in GOLD:
        _record(svc, did)
    for t in POL:
        svc.detect_repeats(t)
    raw = psycopg.connect(app, autocommit=True)          # bda_app, no tenant set unless a test sets one
    yield {"owner": owner, "app": app, "store": store, "svc": svc, "raw": raw}
    raw.close()


def _count(raw, table, tenant=None):
    with raw.transaction():
        if tenant:
            raw.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant,))
        return raw.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_owner_sees_all_tenants_app_sees_one(world):
    import psycopg
    with psycopg.connect(world["owner"]) as su:          # superuser: ground truth
        total = su.execute("SELECT count(*), count(DISTINCT tenant_id) FROM decisions").fetchone()
    assert total == (20, 3)
    for t in POL:                                         # app role: unfiltered SELECT returns one tenant only
        rows = world["store"].all(t, "SELECT tenant_id, dispute_id FROM decisions")
        assert rows and {r["tenant_id"] for r in rows} == {t}
        assert len(rows) == sum(1 for g in GOLD.values() if g["tenant"] == t)


def test_no_tenant_set_means_no_rows(world):
    for table in TABLES:
        assert _count(world["raw"], table) == 0, table


def test_unfiltered_select_on_every_table_is_scoped(world):
    for table in TABLES:
        for t in POL:
            rows = world["store"].all(t, f"SELECT tenant_id FROM {table}")
            assert {r["tenant_id"] for r in rows} <= {t}, (table, t)
    assert len(world["store"].all("tenant-b", "SELECT * FROM alerts")) == 1
    assert world["store"].all("tenant-a", "SELECT * FROM alerts") == []


def test_cannot_read_another_tenants_row_by_id(world):
    b_dispute = "D-B03"
    assert world["store"].one("tenant-a", "SELECT * FROM decisions WHERE dispute_id=?", b_dispute) is None
    assert world["store"].one("tenant-b", "SELECT * FROM decisions WHERE dispute_id=?", b_dispute) is not None


def test_cannot_update_another_tenants_row(world):
    with world["store"].tx("tenant-a") as db:
        n = db.execute("UPDATE decisions SET status='closed' WHERE dispute_id='D-B03'").rowcount
    assert n == 0
    assert world["store"].one("tenant-b", "SELECT status FROM decisions WHERE dispute_id='D-B03'")["status"] == "awaiting_approval"


def test_cannot_insert_a_row_for_another_tenant(world):
    import psycopg
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="row-level security"):
        with world["store"].tx("tenant-a") as db:
            db.execute("INSERT INTO alerts VALUES ('alr_x','tenant-b','{}','[]',1,'2026-12-01','2026-12-01','[]',now())")


def test_cannot_move_a_row_to_another_tenant(world):
    import psycopg
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="row-level security"):
        with world["store"].tx("tenant-a") as db:
            db.execute("UPDATE decisions SET tenant_id='tenant-b' WHERE dispute_id='D-A01'")


def test_approval_cannot_point_at_another_tenants_decision(world):
    """Composite foreign key: an approval's (tenant, dispute) must be a decision of the same tenant."""
    import psycopg
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with world["store"].tx("tenant-a") as db:
            db.execute("INSERT INTO approvals VALUES ('apr_x','tenant-a','D-B03',100,'h','above_approval_limit',"
                       "'pending',NULL,NULL,now())")


def test_credit_key_must_name_its_tenant(world):
    import psycopg
    with pytest.raises(psycopg.errors.CheckViolation):
        with world["store"].tx("tenant-a") as db:
            db.execute("INSERT INTO credits VALUES ('bda-tenant-b-D-A01-x','tenant-a','D-A01','inv','credit_note',1,"
                       "NULL,'pending',now())")


def test_app_role_cannot_escape(world):
    import psycopg
    raw = world["raw"]
    for stmt, err in [
        ("SELECT * FROM api_keys", psycopg.errors.InsufficientPrivilege),
        ("DELETE FROM decisions", psycopg.errors.InsufficientPrivilege),
        ("ALTER TABLE decisions DISABLE ROW LEVEL SECURITY", psycopg.errors.InsufficientPrivilege),
        ("SET ROLE bda_owner", psycopg.errors.InsufficientPrivilege),
        ("SET row_security = off; SELECT count(*) FROM decisions", psycopg.errors.InsufficientPrivilege),
    ]:
        with pytest.raises(err):
            with raw.transaction():
                raw.execute("SELECT set_config('app.tenant_id', 'tenant-a', true)")
                raw.execute(stmt)


def test_tenant_setting_does_not_leak_between_transactions(world):
    raw = world["raw"]
    assert _count(raw, "decisions", "tenant-a") > 0
    assert _count(raw, "decisions") == 0                  # SET LOCAL ended with the transaction


def test_store_refuses_operations_without_a_tenant(world):
    with pytest.raises(ValueError):
        world["store"].all("", "SELECT * FROM decisions")


def test_cross_tenant_approval_is_not_found(world):
    """I8: an approver of tenant-a cannot act on tenant-c's approval, even knowing its id and hash."""
    svc = world["svc"]
    a = world["store"].one("tenant-c", "SELECT * FROM approvals WHERE dispute_id='D-C03'")
    with pytest.raises(PolicyViolation, match="not found"):
        svc.decide_approval("tenant-a", a["approval_id"], True, "x@a", a["credit_minor"], a["decision_hash"])
    assert world["store"].one("tenant-c", "SELECT status FROM approvals WHERE dispute_id='D-C03'")["status"] == "pending"


def test_api_key_resolution(pg):
    import psycopg
    owner, app = pg.database()
    key = "k_" + "1" * 40
    h = hashlib.sha256(key.encode()).hexdigest()
    with psycopg.connect(owner, autocommit=True) as c:
        c.execute("INSERT INTO api_keys (key_sha256, tenant_id, role, label) VALUES (%s,'tenant-b','approver','t')", (h,))
    s = PgStore(app)
    pg.stores.append(s)
    assert s.resolve_api_key(h) == {"tenant_id": "tenant-b", "role": "approver"}
    assert s.resolve_api_key("0" * 64) is None
    with psycopg.connect(owner, autocommit=True) as c:      # suspended tenant: key stops working
        c.execute("UPDATE tenants SET status='suspended' WHERE tenant_id='tenant-b'")
    assert s.resolve_api_key(h) is None

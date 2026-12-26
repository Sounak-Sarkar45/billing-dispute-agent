"""Area 6 security: no credit above a tenant's approval limit without an approval.

The code routes such credits to approval and the approver must confirm the exact amount and decision
(tests/test_decisions.py, tests/test_frontends.py). These tests show the database enforces the same rule on its own,
underneath the code: a credit row is written before Stripe is called, and the database refuses the row unless the
amount is within the limit or an approved approval matches the dispute, the amount and the current decision.
Run on SQLite and PostgreSQL; the bypass attempts run as the application's own PostgreSQL role.
"""
from __future__ import annotations

import random
import uuid

import pytest

import bda.decisions.service as service_mod
from bda.decisions.service import DecisionService, DryRunWriter
from bda.decisions.store import PgStore, dumps, now
from test_decisions import INPUTS, PASS, POL, SRC, record

LIMIT_C = POL["tenant-c"]["approval_limit_minor"]


def refused(exc: BaseException) -> bool:
    return "approval limit" in str(exc)


def insert_credit(store, tenant, did, amount, invoice="in_x"):
    with store.tx(tenant) as db:
        db.execute("INSERT INTO credits VALUES (?,?,?,?,?,?,?,?,?)",
                   (f"bda-{tenant}-{did}-{uuid.uuid4().hex[:8]}", tenant, did, invoice, "credit_note", amount, None,
                    "pending", now()))


def insert_decision(store, tenant, did, dh, credit):
    with store.tx(tenant) as db:
        db.execute("INSERT INTO decisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (did, tenant, "in_x", None, "2026-12-01", "valid", "tax_error", None, None, credit, credit,
                    "credit_note", None, dh, "approval", "awaiting_approval", dumps({}), now()))


def insert_approval(store, tenant, did, dh, credit, status):
    with store.tx(tenant) as db:
        db.execute("INSERT INTO approvals VALUES (?,?,?,?,?,?,?,?,?,?)",
                   ("apr_" + uuid.uuid4().hex[:12], tenant, did, credit, dh, "above_approval_limit", status, None,
                    None, now()))


@pytest.fixture
def svc(make_store):
    writers = {t: DryRunWriter() for t in POL}
    return DecisionService(make_store(), writers), writers


# ------------------------------------------------------------------ the database refuses on its own
def test_direct_write_above_limit_is_refused(svc):
    s, _ = svc
    out = record(s, "D-C03")                                   # 561,974 > tenant-c limit: awaiting approval
    assert out["route"] == "approval" and out["credit_minor"] > LIMIT_C
    with pytest.raises(Exception) as e:
        insert_credit(s.store, "tenant-c", "D-C03", out["credit_minor"])
    assert refused(e.value)
    insert_credit(s.store, "tenant-c", "D-C03", LIMIT_C)        # within the limit: the guard has no objection


def test_only_a_matching_approved_approval_opens_it(svc):
    s, w = svc
    out = record(s, "D-C03")
    amount, aid = out["credit_minor"], out["approval_id"]
    with s.store.tx("tenant-c") as db:                          # rejected approval: still refused
        db.execute("UPDATE approvals SET status='rejected' WHERE tenant_id=? AND approval_id=?", ("tenant-c", aid))
    with pytest.raises(Exception) as e:
        insert_credit(s.store, "tenant-c", "D-C03", amount)
    assert refused(e.value)
    with s.store.tx("tenant-c") as db:                          # approved, but the decision changed since
        db.execute("UPDATE approvals SET status='approved' WHERE tenant_id=? AND approval_id=?", ("tenant-c", aid))
        db.execute("UPDATE decisions SET decision_hash='changed' WHERE tenant_id=? AND dispute_id=?",
                   ("tenant-c", "D-C03"))
    with pytest.raises(Exception) as e:
        insert_credit(s.store, "tenant-c", "D-C03", amount)
    assert refused(e.value)
    with s.store.tx("tenant-c") as db:                          # approved for the current decision: a different
        db.execute("UPDATE decisions SET decision_hash=? WHERE tenant_id=? AND dispute_id=?",   # amount is refused
                   (out["decision_hash"], "tenant-c", "D-C03"))
    with pytest.raises(Exception) as e:
        insert_credit(s.store, "tenant-c", "D-C03", amount + 1)
    assert refused(e.value)
    insert_credit(s.store, "tenant-c", "D-C03", amount)          # exact match: accepted
    assert not w["tenant-c"].calls                              # (direct writes never reach the money system)


def test_money_does_not_move_even_if_the_code_misjudges_the_policy(svc, monkeypatch):
    """A bug that routes an above-limit credit straight to issuing is stopped by the database before Stripe."""
    s, w = svc
    real = service_mod.evaluate_credit
    monkeypatch.setattr(service_mod, "evaluate_credit",
                        lambda *a, **k: {**real(*a, **k), "requires_approval": False, "approval_reason": None})
    with pytest.raises(Exception) as e:
        record(s, "D-C03")
    assert refused(e.value)
    assert not w["tenant-c"].calls                              # no credit note, no refund


def test_approval_through_the_service_still_works(svc):
    s, w = svc
    out = record(s, "D-C03")
    res = s.decide_approval("tenant-c", out["approval_id"], True, "lead@annualis", out["credit_minor"],
                            out["decision_hash"])
    assert res["credit"]["status"] == "issued" and w["tenant-c"].calls[0]["amount"] == out["credit_minor"]


def test_rule_holds_for_random_amounts_and_approvals(make_store):
    """Randomised: a credit row is accepted exactly when amount <= limit or a matching approved approval exists."""
    store = make_store()
    DecisionService(store, {t: DryRunWriter() for t in POL})
    rng = random.Random(20261226)
    for i in range(60):
        did, dh = f"P-{i}", uuid.uuid4().hex
        amount = rng.choice([1, LIMIT_C - 1, LIMIT_C, LIMIT_C + 1, rng.randint(1, 10 * LIMIT_C)])
        insert_decision(store, "tenant-c", did, dh, amount)
        kind = rng.choice(["none", "pending", "rejected", "approved", "approved_other_amount", "approved_old_hash"])
        if kind != "none":
            insert_approval(store, "tenant-c", did, "old" if kind == "approved_old_hash" else dh,
                            amount + 1 if kind == "approved_other_amount" else amount,
                            kind.split("_")[0] if kind != "approved_old_hash" else "approved")
        allowed = amount <= LIMIT_C or kind == "approved"
        try:
            insert_credit(store, "tenant-c", did, amount)
            accepted = True
        except Exception as e:
            assert refused(e), e
            accepted = False
        assert accepted == allowed, (amount, kind)


# ------------------------------------------------------------------ the application role cannot switch it off
@pytest.mark.parametrize("sql", [
    "SET session_replication_role = replica",                                   # would skip triggers
    "ALTER TABLE credits DISABLE TRIGGER credits_approval_guard",
    "DROP TRIGGER credits_approval_guard ON credits",
    "CREATE OR REPLACE FUNCTION credits_require_approval() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NEW; END $$",
    "UPDATE tenants SET approval_limit_minor = 1000000000",                      # raise its own limit
    "ALTER TABLE tenants DROP COLUMN approval_limit_minor",
])
def test_application_role_cannot_disable_the_guard(pg, sql):
    import psycopg
    _, app = pg.database()
    with psycopg.connect(app, autocommit=True) as c:
        c.execute("SELECT set_config('app.tenant_id', 'tenant-c', false)")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            c.execute(sql)


def test_no_limit_recorded_means_every_credit_needs_approval(pg):
    """Fail closed: a tenant without a limit in the database gets no credit without approval, and the service
    refuses to start when the database and the policy file disagree."""
    import psycopg
    owner, app = pg.database()
    with psycopg.connect(owner, autocommit=True) as c:
        c.execute("UPDATE tenants SET approval_limit_minor = NULL WHERE tenant_id = 'tenant-c'")
    store = PgStore(app)
    with pytest.raises(RuntimeError, match="approval limit for tenant-c"):
        DecisionService(store, {t: DryRunWriter() for t in POL})
    insert_decision(store, "tenant-c", "P-1", "h", 1)
    with pytest.raises(Exception) as e:
        insert_credit(store, "tenant-c", "P-1", 1)                # even one cent
    assert refused(e.value)
    store.close()

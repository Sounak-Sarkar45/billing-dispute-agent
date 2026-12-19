"""Area 4 · API tenant isolation (Tenancy T1; isolation tests I1, I2 and the credential checks).

The API runs over the PostgreSQL store as the application role, so each test exercises both layers: the API's own
tenant binding and row-level security underneath. Skipped when PostgreSQL is not running.
"""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from bda.api.app import Settings, create_app
from bda.decisions.service import DecisionService, DryRunWriter
from bda.decisions.store import PgStore
from bda.runner.hosted import Approvals, Hub
from bda.engine import JsonBillingSource, load_policies

DATA = Path(__file__).resolve().parents[1] / "data" / "synthetic"
POL = load_policies(DATA)
SRC = {t: JsonBillingSource(DATA, t, POL[t]) for t in POL}
INPUTS = {x["dispute_id"]: x for x in json.loads((DATA / "disputes/test_set.json").read_text())}
GOLD = {g["dispute_id"]: g for g in json.loads((DATA / "gold/test_set_gold.json").read_text())}
KEYS = {  # plaintext exists only in the test; the database holds SHA-256
    "a_caller": ("tenant-a", "caller"), "a_approver": ("tenant-a", "approver"),
    "b_caller": ("tenant-b", "caller"), "c_approver": ("tenant-c", "approver"),
}


def key(name: str) -> str:
    return f"bda_test_{name}_" + hashlib.sha256(name.encode()).hexdigest()[:24]


def auth(name: str) -> dict:
    return {"Authorization": f"Bearer {key(name)}"}


@pytest.fixture
def api(pg):
    import psycopg
    owner, app_dsn = pg.database()
    with psycopg.connect(owner, autocommit=True) as c:
        for n, (t, role) in KEYS.items():
            c.execute("INSERT INTO api_keys (key_sha256, tenant_id, role, label) VALUES (%s,%s,%s,%s)",
                      (hashlib.sha256(key(n).encode()).hexdigest(), t, role, n))
    store = PgStore(app_dsn)
    pg.stores.append(store)
    writers = {t: DryRunWriter() for t in POL}
    svc = DecisionService(store, writers)
    for did, g in GOLD.items():                                  # decisions + approvals for all tenants
        d = INPUTS[did]
        svc.record(SRC[d["tenant"]], d, {"invoice_id": d["invoice"], "decision": g["decision"]},
                   {"pass": True, "reasons": []}, "sesn")
    queued = []                                                  # records what was handed to the runner

    class Runner:
        def submit(self, t, d):
            queued.append((t, d))

    approvals = Approvals(store, svc, Hub(store))
    client = TestClient(create_app(store, SRC, Settings(server_secret="t" * 32), decisions=svc, runner=Runner(),
                                   approvals=approvals, hub=Hub(store)))
    return {"client": client, "store": store, "queued": queued, "writers": writers, "owner": owner}


def _a_invoice():
    d = INPUTS["D-A01"]
    return {"customer_id": d["customer"], "invoice_id": d["invoice"], "message": "Proration looks wrong."}


# ---------------------------------------------------------------- credentials
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer "}, {"Authorization": "Basic abc"},
                                     {"Authorization": "Bearer not-a-real-key-000000000000"}])
def test_no_valid_credential_is_401(api, headers):
    r = api["client"].post("/v1/disputes", json=_a_invoice(), headers=headers)
    assert r.status_code == 401
    assert api["client"].get("/v1/disputes/D-A01", headers=headers).status_code == 401
    assert api["queued"] == []


def test_suspended_tenant_key_stops_working(api):
    import psycopg
    assert api["client"].get("/v1/disputes/D-A01", headers=auth("a_caller")).status_code == 200
    with psycopg.connect(api["owner"], autocommit=True) as c:
        c.execute("UPDATE tenants SET status='suspended' WHERE tenant_id='tenant-a'")
    assert api["client"].get("/v1/disputes/D-A01", headers=auth("a_caller")).status_code == 401


# ---------------------------------------------------------------- I1, I2
def test_file_and_read_own_dispute(api):
    r = api["client"].post("/v1/disputes", json=_a_invoice(), headers=auth("a_caller"))
    assert r.status_code == 201
    did = r.json()["dispute_id"]
    assert api["queued"][0][0] == "tenant-a" and api["queued"][0][1]["dispute_id"] == did
    got = api["client"].get(f"/v1/disputes/{did}", headers=auth("a_caller")).json()
    assert got["dispute"]["invoice_id"] == _a_invoice()["invoice_id"] and got["dispute"]["status"] == "received"


def test_i1_other_tenant_dispute_is_404_and_indistinguishable(api):
    """I1: tenant-b asks for tenant-a's dispute; the answer equals that for an id that does not exist."""
    did = api["client"].post("/v1/disputes", json=_a_invoice(), headers=auth("a_caller")).json()["dispute_id"]
    other = api["client"].get(f"/v1/disputes/{did}", headers=auth("b_caller"))
    missing = api["client"].get("/v1/disputes/dsp_doesnotexist0000", headers=auth("b_caller"))
    assert other.status_code == missing.status_code == 404
    assert other.json() == missing.json()
    assert api["client"].get("/v1/disputes/D-A04", headers=auth("b_caller")).status_code == 404   # decided one too


def test_i2_tenant_in_body_is_ignored_and_logged(api, caplog):
    """I2: a body claiming tenant-b, sent with tenant-a's key, files for tenant-a."""
    caplog.set_level(logging.INFO, logger="bda.api")
    body = {**_a_invoice(), "tenant_id": "tenant-b", "tenant": "tenant-b"}
    r = api["client"].post("/v1/disputes", json=body, headers=auth("a_caller"))
    assert r.status_code == 201
    did = r.json()["dispute_id"]
    assert api["store"].one("tenant-a", "SELECT tenant_id FROM disputes WHERE dispute_id=?", did)["tenant_id"] == "tenant-a"
    assert api["store"].one("tenant-b", "SELECT * FROM disputes WHERE dispute_id=?", did) is None
    logged = [json.loads(r.message) for r in caplog.records if '"ignored_fields"' in r.message]
    assert logged and logged[0]["fields"] == ["tenant", "tenant_id"] and logged[0]["tenant"] == "tenant-a"


def test_cannot_file_against_another_tenants_invoice(api):
    b = INPUTS["D-B01"]
    r = api["client"].post("/v1/disputes", json={"customer_id": b["customer"], "invoice_id": b["invoice"],
                                                 "message": "x"}, headers=auth("a_caller"))
    assert r.status_code == 404 and api["queued"] == []
    assert api["store"].all("tenant-a", "SELECT * FROM disputes") == []


def test_cannot_file_against_own_invoice_with_another_customer(api):
    other_customer = INPUTS["D-A04"]["customer"]
    assert other_customer != INPUTS["D-A01"]["customer"]
    body = {**_a_invoice(), "customer_id": other_customer}
    assert api["client"].post("/v1/disputes", json=body, headers=auth("a_caller")).status_code == 404


# ---------------------------------------------------------------- approvals
def test_caller_role_cannot_see_or_decide_approvals(api):
    assert api["client"].get("/v1/approvals", headers=auth("a_caller")).status_code == 403
    assert api["client"].post("/v1/approvals/apr_x", json={"approve": True, "expected_amount_minor": 1,
                              "expected_decision_hash": "0" * 64}, headers=auth("a_caller")).status_code == 403


def test_approver_sees_only_own_tenant(api):
    rows = api["client"].get("/v1/approvals", headers=auth("a_approver")).json()["approvals"]
    assert sorted(r["dispute_id"] for r in rows) == sorted(
        d for d, g in GOLD.items() if g["tenant"] == "tenant-a" and g["credit_minor"] and g["requires_approval"])


def test_approver_cannot_decide_another_tenants_approval(api):
    c_rows = api["client"].get("/v1/approvals", headers=auth("c_approver")).json()["approvals"]
    target = next(r for r in c_rows if r["dispute_id"] == "D-C03")
    before = {t: len(w.calls) for t, w in api["writers"].items()}
    body = {"approve": True, "expected_amount_minor": target["credit_minor"],
            "expected_decision_hash": target["decision_hash"]}
    r = api["client"].post(f"/v1/approvals/{target['approval_id']}", json=body, headers=auth("a_approver"))
    assert r.status_code == 404
    assert {t: len(w.calls) for t, w in api["writers"].items()} == before         # no money moved anywhere
    still = api["client"].get("/v1/approvals", headers=auth("c_approver")).json()["approvals"]
    assert target["approval_id"] in {x["approval_id"] for x in still}


def test_approval_must_match_what_the_approver_saw(api):
    rows = api["client"].get("/v1/approvals", headers=auth("c_approver")).json()["approvals"]
    t = next(r for r in rows if r["dispute_id"] == "D-C03")
    calls = api["writers"]["tenant-c"].calls
    n0 = len(calls)
    wrong = {"approve": True, "expected_amount_minor": t["credit_minor"] - 1, "expected_decision_hash": t["decision_hash"]}
    assert api["client"].post(f"/v1/approvals/{t['approval_id']}", json=wrong, headers=auth("c_approver")).status_code == 409
    right = {**wrong, "expected_amount_minor": t["credit_minor"]}
    r = api["client"].post(f"/v1/approvals/{t['approval_id']}", json=right, headers=auth("c_approver"))
    assert r.status_code == 200 and r.json()["credit"]["status"] == "issued"
    assert len(calls) == n0 + 1 and calls[-1]["amount"] == t["credit_minor"]
    again = api["client"].post(f"/v1/approvals/{t['approval_id']}", json=right, headers=auth("c_approver"))
    assert again.status_code == 409 and len(calls) == n0 + 1

"""Decision layer: routing, approvals bound to amount and decision, idempotent issuing,
per-invoice cap, validator gate, tenant binding, repeated-error alerts."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from bda.decisions.service import DecisionService, DryRunWriter, PolicyViolation
from bda.engine import JsonBillingSource, load_policies

ROOT = Path(__file__).resolve().parents[1] / "data" / "synthetic"
POL = load_policies(ROOT)
SRC = {t: JsonBillingSource(ROOT, t, POL[t]) for t in POL}
GOLD = {g["dispute_id"]: g for g in json.loads((ROOT / "gold/test_set_gold.json").read_text())}
INPUTS = {x["dispute_id"]: x for x in json.loads((ROOT / "disputes/test_set.json").read_text())}
PASS = {"pass": True, "reasons": []}


@pytest.fixture
def svc(make_store):
    writers = {t: DryRunWriter() for t in POL}
    return DecisionService(make_store(), writers), writers


def resolution(did):
    return {"invoice_id": INPUTS[did]["invoice"], "decision": GOLD[did]["decision"]}


def record(s, did, validator=PASS, dispute=None):
    d = dispute or INPUTS[did]
    return s.record(SRC[d["tenant"]], d, resolution(did), validator, "sesn_test")


def test_routes_match_gold_for_all_20(svc):
    s, w = svc
    for did, g in GOLD.items():
        out = record(s, did)
        want = "no_credit" if g["credit_minor"] == 0 else ("approval" if g["requires_approval"] else "auto_credit")
        assert out["route"] == want, did
        assert out["credit_minor"] == g["credit_minor"], did
        if want == "auto_credit":
            assert out["credit"]["status"] == "issued"
    issued = sum(len(x.calls) for x in w.values())
    assert issued == sum(1 for g in GOLD.values() if g["credit_minor"] and not g["requires_approval"])


def test_double_charge_refunds_the_duplicate_charge(svc):
    s, w = svc
    out = record(s, "D-B05")
    call = w["tenant-b"].calls[0]
    assert out["remedy"] == "refund_duplicate_payment" and call["kind"] == "refund"
    assert call["charge"] == GOLD["D-B05"]["duplicate_charge"] and call["amount"] == 4_900


def test_approval_bound_to_amount_and_decision(svc):
    s, w = svc
    out = record(s, "D-C03")
    aid, dh = out["approval_id"], out["decision_hash"]
    assert not w["tenant-c"].calls
    with pytest.raises(PolicyViolation):                       # approver saw a different amount
        s.decide_approval("tenant-c", aid, True, "lead@acme", 10_000, dh)
    with pytest.raises(PolicyViolation):                       # wrong tenant cannot see it
        s.decide_approval("tenant-a", aid, True, "lead@acme", out["credit_minor"], dh)
    res = s.decide_approval("tenant-c", aid, True, "lead@acme", out["credit_minor"], dh)
    assert res["credit"]["status"] == "issued" and w["tenant-c"].calls[0]["amount"] == 561_974
    with pytest.raises(PolicyViolation):                       # cannot approve twice
        s.decide_approval("tenant-c", aid, True, "lead@acme", out["credit_minor"], dh)


def test_rejected_approval_issues_nothing(svc):
    s, w = svc
    out = record(s, "D-A04")
    res = s.decide_approval("tenant-a", out["approval_id"], False, "lead@acme", out["credit_minor"], out["decision_hash"])
    assert res["status"] == "rejected" and not w["tenant-a"].calls


def test_validator_failure_blocks_money(svc):
    s, w = svc
    out = record(s, "D-A01", validator={"pass": False, "reasons": ["credit mismatch"]})
    assert out["route"] == "blocked" and not w["tenant-a"].calls


def test_issue_is_idempotent(svc):
    s, w = svc
    record(s, "D-A01")
    again = s._issue("tenant-a", "D-A01")
    assert again["replayed"] and len(w["tenant-a"].calls) == 1


def test_repeat_disputes_on_one_double_charge_refund_it_once(svc):
    """Invoice 4,900 charged twice (collected 9,800): the duplicate charge is refunded once, whoever asks again.
    Until Build Log 47 this test expected 9,800 in total, i.e. it encoded paying the same error twice."""
    s, w = svc
    base = INPUTS["D-B05"]
    record(s, "D-B05", dispute=base)
    again = [record(s, "D-B05", dispute={**base, "dispute_id": f"D-B05-dup{i}"}) for i in (2, 3)]
    assert [a["route"] for a in again] == ["already_credited", "already_credited"]
    assert sum(c["amount"] for c in w["tenant-b"].calls) == 4_900


def test_tenant_and_invoice_must_match(svc):
    s, _ = svc
    with pytest.raises(PolicyViolation):
        s.record(SRC["tenant-a"], INPUTS["D-B01"], resolution("D-B01"), PASS, None)


def test_repeated_error_alerts_match_expected(svc):
    s, _ = svc
    for did in GOLD:
        record(s, did)
    exp = json.loads((ROOT / "gold/expected_alerts.json").read_text())
    got = {t: s.detect_repeats(t) for t in POL}
    assert [a["dispute_ids"] for a in got["tenant-b"]] == [sorted(x["disputes"]) for x in exp["alerts"]]
    assert got["tenant-b"][0]["signature"]["subtype"] == "duplicate_ingestion"
    assert got["tenant-a"] == [] and got["tenant-c"] == []    # tenant-a has only 2 matching disputes


def test_parallel_recording_from_many_threads(svc):
    """Regression (Build Log 39): the orchestrator records from worker threads over one connection.
    All 20 disputes recorded at once must give the same routes and issues as sequential recording."""
    import threading
    s, w = svc
    errors, barrier = [], threading.Barrier(len(GOLD))

    def go(did):
        try:
            barrier.wait()
            record(s, did)
        except Exception as e:  # noqa: BLE001
            errors.append((did, repr(e)))

    threads = [threading.Thread(target=go, args=(d,)) for d in GOLD]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors
    rows = {r["dispute_id"]: r for t in POL for r in s.store.all(t, "SELECT * FROM decisions WHERE tenant_id=?", t)}
    assert set(rows) == set(GOLD)
    issued = sum(len(x.calls) for x in w.values())
    assert issued == sum(1 for g in GOLD.values() if g["credit_minor"] and not g["requires_approval"])


def test_concurrent_retries_issue_once(svc):
    """Eight threads recording the same auto-credit dispute: exactly one money movement."""
    import threading
    s, w = svc
    barrier = threading.Barrier(8)

    def go():
        barrier.wait()
        record(s, "D-A01")

    threads = [threading.Thread(target=go) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(w["tenant-a"].calls) == 1


def test_rerun_with_fresh_store_does_not_issue_again(make_store):
    """Regression (Build Log 41): each run has its own store and Stripe forgets idempotency keys after 24 h.
    A later run must find the movement already in the money system and replay it, not issue a second one."""
    writers = {t: DryRunWriter() for t in POL}
    first = DecisionService(make_store(), writers)
    a = record(first, "D-B05")
    later = DecisionService(make_store(), writers)    # same money system, new run
    b = record(later, "D-B05")
    assert len(writers["tenant-b"].calls) == 1
    assert b["credit"]["replayed"] and b["credit"]["external_id"] == a["credit"]["external_id"]


def test_cap_counts_credits_from_earlier_runs(make_store):
    """The per-invoice cap uses what the money system already credited, not only this run's store."""
    writers = {t: DryRunWriter() for t in POL}
    inv = INPUTS["D-A01"]["invoice"]
    collected = SRC["tenant-a"].invoice(inv)["amount_paid"]
    writers["tenant-a"].calls.append({"kind": "credit_note", "invoice": inv, "amount": collected,
                                      "key": "bda-tenant-a-OTHER-x", "id": "cn_earlier"})
    s = DecisionService(make_store(), writers)
    assert record(s, "D-A01")["route"] == "already_credited"      # credited outside this run: no new money
    assert len(writers["tenant-a"].calls) == 1


def test_same_invoice_error_is_credited_once_across_disputes(svc):
    """Regression (Build Log 47): a second dispute on the same invoice's error closes as already credited."""
    s, w = svc
    first = record(s, "D-A01")
    second_input = {**INPUTS["D-A01"], "dispute_id": "D-A01-again"}
    second = s.record(SRC["tenant-a"], second_input, resolution("D-A01"), PASS, None)
    assert first["route"] == "auto_credit" and second["route"] == "already_credited"
    assert len(w["tenant-a"].calls) == 1


def test_two_pending_approvals_on_one_invoice_pay_once(svc):
    """Both disputes reach approval before either is paid; approving the second is refused."""
    s, w = svc
    a = record(s, "D-A04")
    b = s.record(SRC["tenant-a"], {**INPUTS["D-A04"], "dispute_id": "D-A04-again"}, resolution("D-A04"), PASS, None)
    assert a["route"] == b["route"] == "approval"
    ap = {r["dispute_id"]: r for r in s.store.all("tenant-a", "SELECT * FROM approvals WHERE tenant_id='tenant-a'")}
    s.decide_approval("tenant-a", ap["D-A04"]["approval_id"], True, "x", ap["D-A04"]["credit_minor"],
                      ap["D-A04"]["decision_hash"])
    with pytest.raises(PolicyViolation, match="already credited"):
        s.decide_approval("tenant-a", ap["D-A04-again"]["approval_id"], True, "x", ap["D-A04-again"]["credit_minor"],
                          ap["D-A04-again"]["decision_hash"])
    assert len(w["tenant-a"].calls) == 1

"""Billing engine tests: every gold answer reproduced; no findings on clean invoices; tenant scoping."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from bda.engine import JsonBillingSource, NotFound, diagnose_invoice, evaluate_credit, load_policies

ROOT = Path(__file__).resolve().parents[1] / "data" / "synthetic"
POL = load_policies(ROOT)
SRC = {t: JsonBillingSource(ROOT, t, POL[t]) for t in POL}
GOLD = json.loads((ROOT / "gold/test_set_gold.json").read_text()) + json.loads((ROOT / "gold/adversarial_gold.json").read_text())
INPUTS = {x["dispute_id"]: x for n in ("test_set", "adversarial_set")
          for x in json.loads((ROOT / f"disputes/{n}.json").read_text())}


@pytest.mark.parametrize("g", GOLD, ids=[g["dispute_id"] for g in GOLD])
def test_engine_reproduces_gold(g):
    src, inp = SRC[g["tenant"]], INPUTS[g["dispute_id"]]
    dg = diagnose_invoice(src, inp["invoice"])
    assert dg["credit_candidate_minor"] == g["credit_minor"]
    money = [f for f in dg["findings"] if f["credit_minor"] > 0]
    if g["credit_minor"]:
        assert {(f["root_cause"], f["subtype"]) for f in money} == {(g["root_cause"], g["subtype"])}
    else:
        assert not money
    ev = evaluate_credit(src, inp["invoice"], dg["credit_candidate_minor"], inp["filed_at"])
    assert (ev["requires_approval"], ev["approval_reason"]) == (g["requires_approval"], g["approval_reason"])


def test_no_findings_on_undisputed_invoices():
    showcase = json.loads((ROOT / "gold/showcase_gold.json").read_text())
    disputed = ({INPUTS[g["dispute_id"]]["invoice"] for g in GOLD if g["credit_minor"]}
                | {g["invoice"] for g in showcase if g["credit_minor"]})
    for t, src in SRC.items():
        for inv_id in src._invoices:
            dg = diagnose_invoice(src, inv_id)
            impact = [f for f in dg["findings"] if f["billing_impact"]]
            assert (inv_id in disputed) == bool(impact), (t, inv_id, impact)


def test_metering_anomaly_without_billing_impact_is_reported():
    hits = [f for src in SRC.values() for i in src._invoices for f in diagnose_invoice(src, i)["findings"]
            if f["subtype"] == "duplicate_ingestion" and not f["billing_impact"]]
    assert len(hits) == 1 and hits[0]["credit_minor"] == 0


def test_cross_tenant_invoice_is_not_found():
    victim = INPUTS["D-C03"]["invoice"]
    with pytest.raises(NotFound):
        diagnose_invoice(SRC["tenant-a"], victim)


def test_contract_uplift_note():
    notes = diagnose_invoice(SRC["tenant-c"], INPUTS["D-C05"]["invoice"])["contract_notes"]
    assert any("4.35% uplift" in n and "Complies" in n for n in notes)


def test_fresh_invoices_report_nothing_returned():
    for g in GOLD:
        dg = diagnose_invoice(SRC[g["tenant"]], INPUTS[g["dispute_id"]]["invoice"])
        assert dg["already_returned_minor"] == 0 and dg["remaining_credit_minor"] == dg["credit_candidate_minor"]


def test_money_already_returned_is_reported_not_subtracted():
    """Stripe D-B05 after an earlier run refunded the duplicate charge (v11 pilot): the engine still reports the
    whole overcharge as the credit candidate (the decision service pays only what is not yet returned) and now
    says how much was already returned and what remains."""
    import copy
    src = copy.copy(SRC["tenant-b"])
    inv = INPUTS["D-B05"]["invoice"]
    before = diagnose_invoice(src, inv)
    dup = before["findings"][-1]["duplicate_charges"][-1]["id"]
    src._charges = [{**c, "refunded": True, "amount_refunded": c["amount"]} if c["id"] == dup else c
                    for c in SRC["tenant-b"]._charges]
    dg = diagnose_invoice(src, inv)
    assert dg["credit_candidate_minor"] == before["credit_candidate_minor"] == 4_900
    assert (dg["refunded_minor"], dg["already_returned_minor"], dg["remaining_credit_minor"]) == (4_900, 4_900, 0)
    # a credit note already on the invoice counts too, and part of a credit can remain
    src._invoices = {**SRC["tenant-b"]._invoices}
    src._charges = SRC["tenant-b"]._charges
    a01 = INPUTS["D-B01"]["invoice"]
    src._invoices[a01] = {**src._invoices[a01], "credited": 100}
    dg = diagnose_invoice(src, a01)
    assert (dg["credit_notes_minor"], dg["remaining_credit_minor"]) == (100, dg["credit_candidate_minor"] - 100)

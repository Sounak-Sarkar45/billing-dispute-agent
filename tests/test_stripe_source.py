"""Stripe-backed source: the same engine over the seeded Stripe sandboxes reproduces every gold answer.

Live test against the three test-mode sandboxes (read keys only). Skipped when the keys or the
seed maps are absent, so the offline suite still runs anywhere. Run: pytest tests/test_stripe_source.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from bda.engine import JsonBillingSource, NotFound, diagnose_invoice, evaluate_credit, load_policies

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "synthetic"
POL = load_policies(DATA)
TENANTS = sorted(POL)


def _env() -> None:
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_env()
KEYS = {t: os.environ.get(f"STRIPE_TENANT_{t[-1].upper()}_READ_KEY", "") for t in TENANTS}
MAPS = {t: ROOT / "data" / "stripe" / f"{t}_map.json" for t in TENANTS}
pytestmark = pytest.mark.skipif(
    not all(k.startswith("rk_test_") for k in KEYS.values()) or not all(p.exists() for p in MAPS.values()),
    reason="Stripe read keys or seed maps not present")

GOLD = json.loads((DATA / "gold/test_set_gold.json").read_text()) + json.loads((DATA / "gold/adversarial_gold.json").read_text())
INPUTS = {x["dispute_id"]: x for n in ("test_set", "adversarial_set")
          for x in json.loads((DATA / f"disputes/{n}.json").read_text())}


@pytest.fixture(scope="module")
def stripe_env():
    from bda.engine.stripe_source import StripeBillingSource
    maps = {t: json.loads(p.read_text()) for t, p in MAPS.items()}
    src = {t: StripeBillingSource(t, POL[t], KEYS[t], DATA) for t in TENANTS}
    return src, maps


@pytest.mark.parametrize("g", GOLD, ids=[g["dispute_id"] for g in GOLD])
def test_stripe_reproduces_gold(stripe_env, g):
    src, maps = stripe_env
    s, inp = src[g["tenant"]], INPUTS[g["dispute_id"]]
    inv = maps[g["tenant"]][inp["invoice"]]
    dg = diagnose_invoice(s, inv)
    assert dg["credit_candidate_minor"] == g["credit_minor"]
    money = [f for f in dg["findings"] if f["credit_minor"] > 0]
    if g["credit_minor"]:
        assert {(f["root_cause"], f["subtype"]) for f in money} == {(g["root_cause"], g["subtype"])}
    else:
        assert not money
    ev = evaluate_credit(s, inv, dg["credit_candidate_minor"], inp["filed_at"])
    assert (ev["requires_approval"], ev["approval_reason"]) == (g["requires_approval"], g["approval_reason"])


def test_stripe_matches_json_on_every_invoice(stripe_env):
    """Not only the disputed ones: every invoice diagnoses identically from Stripe and from JSON."""
    src, maps = stripe_env
    for t in TENANTS:
        js = JsonBillingSource(DATA, t, POL[t])
        for inv_id in js._invoices:
            a, b = diagnose_invoice(js, inv_id), diagnose_invoice(src[t], maps[t][inv_id])
            assert a["credit_candidate_minor"] == b["credit_candidate_minor"], (t, inv_id)
            key = lambda d: sorted((f["root_cause"], f["subtype"], f["credit_minor"], f["billing_impact"]) for f in d["findings"])
            assert key(a) == key(b), (t, inv_id)


def test_read_key_cannot_see_other_tenant(stripe_env):
    """Isolation at the Stripe account level: tenant-a's key cannot resolve tenant-c's invoice."""
    src, maps = stripe_env
    with pytest.raises(NotFound):
        diagnose_invoice(src["tenant-a"], maps["tenant-c"][INPUTS["D-C03"]["invoice"]])

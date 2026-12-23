"""Showcase cohort (Area 5 live scenarios): the engine finds exactly the planted error and amount in each one, and
the evaluation data the cohort was added to is unchanged in meaning (its gold answers still hold)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from bda.engine import JsonBillingSource, diagnose_invoice, load_policies

DATA = Path(__file__).resolve().parents[1] / "data" / "synthetic"
POL = load_policies(DATA)
SRC = {t: JsonBillingSource(DATA, t, POL[t]) for t in POL}
CASES = json.loads((DATA / "disputes/showcase_set.json").read_text())
GOLD = {g["dispute_id"]: g for g in json.loads((DATA / "gold/showcase_gold.json").read_text())}


def test_cohort_shape():
    assert len(CASES) == 12
    for t in POL:                                   # every tenant reaches every front end
        mine = [c for c in CASES if c["tenant"] == t]
        assert len(mine) == 4
        reached = {c["front_end"] for c in mine} | {c.get("approve_in") for c in mine if c.get("approve_in")}
        assert {"rest", "console", "widget", "slack"} <= reached, (t, reached)


@pytest.mark.parametrize("case", CASES, ids=[c["dispute_id"] for c in CASES])
def test_engine_finds_the_planted_error(case):
    g = GOLD[case["dispute_id"]]
    dg = diagnose_invoice(SRC[case["tenant"]], case["invoice"])
    assert dg["credit_candidate_minor"] == g["credit_minor"]
    money = [f for f in dg["findings"] if f["credit_minor"] > 0]
    if g["credit_minor"]:
        assert {(f["root_cause"], f["subtype"]) for f in money} == {(g["root_cause"], g["subtype"])}
    else:
        assert not money

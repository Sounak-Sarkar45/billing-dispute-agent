"""The code validator that replaced the Lead's output check in agents v8 (Area 6).

Every answer recorded from the production agents passes it; each kind of wrong answer is caught. A failed check
routes the dispute to "blocked": no money moves (tests/test_decisions.py::test_validator_failure_blocks_money).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from bda.engine import JsonBillingSource, load_policies
from bda.orchestrator.run_dispute import engine_note, validate_decision

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "synthetic"
POL = load_policies(DATA)
INPUTS = {x["dispute_id"]: x for n in ("test_set", "adversarial_set")
          for x in json.loads((DATA / f"disputes/{n}.json").read_text())}
RECORDED = ROOT / "runs" / "disputes" / "20261213T114936Z"       # agents v5, JSON billing source, 23 disputes


def load(did):
    d = INPUTS[did]
    rec = RECORDED / did
    res = json.loads((rec / "resolution.json").read_text())
    files = {f: (rec / f).read_text() for f in ("customer_reply.md", "internal_note.md")}
    return JsonBillingSource(DATA, d["tenant"], POL[d["tenant"]]), d, res, files


@pytest.mark.parametrize("did", sorted(p.name for p in RECORDED.iterdir() if (p / "resolution.json").exists()))
def test_recorded_production_answers_pass(did):
    v = validate_decision(*load(did))
    assert v["pass"], v["reasons"]


def broken(did, change):
    src, d, res, files = load(did)
    res, files = copy.deepcopy(res), dict(files)
    change(res, files)
    return validate_decision(src, d, res, files)


def test_wrong_root_cause_blocked():
    v = broken("D-A01", lambda r, f: r.update(root_cause="tax_error"))
    assert not v["pass"] and any("root_cause" in x for x in v["reasons"])


def test_wrong_remedy_blocked():
    v = broken("D-B05", lambda r, f: r.update(remedy="credit_note"))          # a double charge must be refunded
    assert not v["pass"] and any("remedy" in x for x in v["reasons"])


def test_unknown_decision_word_blocked():
    v = broken("D-A01", lambda r, f: r.update(decision="approved"))
    assert not v["pass"] and any("decision" in x for x in v["reasons"])


def test_reply_with_internal_id_blocked():
    v = broken("D-A01", lambda r, f: f.update({"customer_reply.md": f["customer_reply.md"] + " Ref in_syn_a_0004."}))
    assert not v["pass"] and any("object id" in x for x in v["reasons"])


def test_reply_promising_a_credit_that_needs_approval_blocked():
    did = next(k for k in INPUTS if k.startswith("D-") and (RECORDED / k / "resolution.json").exists()
               and json.loads((RECORDED / k / "resolution.json").read_text())["requires_approval"])
    v = broken(did, lambda r, f: f.update({"customer_reply.md": "Hello, we will credit you. Regards"}))
    assert not v["pass"] and any("pending review" in x for x in v["reasons"])


def test_missing_reply_blocked():
    v = broken("D-A01", lambda r, f: f.update({"customer_reply.md": ""}))
    assert not v["pass"] and any("reply missing" in x for x in v["reasons"])


def test_engine_note_carries_the_exact_formula():
    src, d, _, _ = load("D-A01")
    note = engine_note(src, d)
    assert "-(2500 x 10) x 29/31 days (unused team)" in note and "credit candidate 468" in note
    src, d, _, _ = load("D-A03")                                             # bill correct: no findings
    assert "credit candidate 0" in engine_note(src, d)

"""Tests for the synthetic dataset: determinism, validity, and validator sensitivity."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from bda.datagen.generate import generate
from bda.datagen.validate import validate

HAND_CALCULATED_CREDITS = {  # cents, computed by hand from the scenario definitions
    "D-A01": 468, "D-A02": 9_600, "D-A03": 0, "D-A04": 14_000, "D-A05": 5_000, "D-A06": 213, "D-A07": 0,
    "D-B01": 360, "D-B02": 260, "D-B03": 24_000, "D-B04": 0, "D-B05": 4_900, "D-B06": 480, "D-B07": 0,
    "D-C01": 53_250, "D-C02": 1_438, "D-C03": 561_974, "D-C04": 0, "D-C05": 130_650, "D-C06": 600_000,
}


@pytest.fixture(scope="module")
def data(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("synthetic")
    generate(out)
    return out


def digest(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*.json")):
        h.update(p.relative_to(root).as_posix().encode()); h.update(p.read_bytes())
    return h.hexdigest()


def test_generation_is_deterministic(data, tmp_path):
    generate(tmp_path)
    assert digest(tmp_path) == digest(data)


def test_validator_passes(data):
    ck = validate(data)
    assert ck.failures == [], ck.failures
    assert ck.passed > 1000


def test_gold_matches_hand_calculation(data):
    gold = {g["dispute_id"]: g["credit_minor"] for g in json.loads((data / "gold/test_set_gold.json").read_text())}
    assert gold == HAND_CALCULATED_CREDITS


def test_test_set_composition(data):
    gold = json.loads((data / "gold/test_set_gold.json").read_text())
    assert len(gold) == 20
    assert {g["decision"] for g in gold} == {"valid", "partly_valid", "invalid"}
    causes = {g["root_cause"] for g in gold}
    assert {"proration_error", "double_charge", "plan_change_timing", "tax_error", "metering_bug"} <= causes
    assert any(g["credit_minor"] == 5_000 and g["tenant"] == "tenant-a" and not g["requires_approval"] for g in gold)
    assert any(g["approval_reason"] == "outside_refund_window" for g in gold)


def _mutate(src: Path, dst: Path, rel: str, fn) -> list[str]:
    shutil.copytree(src, dst)
    p = dst / rel
    obj = json.loads(p.read_text()); fn(obj); p.write_text(json.dumps(obj))
    return validate(dst).failures


MUTATIONS = {
    "gold credit off by one cent": ("gold/test_set_gold.json",
                                    lambda g: g[0].__setitem__("credit_minor", g[0]["credit_minor"] + 1)),
    "clean invoice amount changed": ("tenant-a/invoices.json",
                                     lambda i: [i[-1]["lines"][0].__setitem__("amount", i[-1]["lines"][0]["amount"] + 100),
                                                i[-1].__setitem__("subtotal", i[-1]["subtotal"] + 100),
                                                i[-1].__setitem__("total", i[-1]["total"] + 100)]),
    "gold leaked into agent inputs": ("disputes/test_set.json", lambda d: d[0].__setitem__("credit_minor", 1)),
    "approval flag flipped": ("gold/test_set_gold.json",
                              lambda g: g[1].__setitem__("requires_approval", not g[1]["requires_approval"])),
    "exemption certificate removed": ("tenant-c/contracts.json",
                                      lambda cs: [c.pop("tax_exemption") for c in cs if "tax_exemption" in c]),
    "alert threshold changed": ("manifest.json", lambda m: m["repeat_alert"].__setitem__("threshold", 2)),
}


@pytest.mark.parametrize("name", list(MUTATIONS))
def test_validator_detects_mutation(data, tmp_path, name):
    rel, fn = MUTATIONS[name]
    assert _mutate(data, tmp_path / "m", rel, fn), f"validator missed: {name}"

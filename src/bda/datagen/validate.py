"""Independent validator for the synthetic dataset.

Reads only the generated JSON files and policies.json. It never imports the
generator. For every invoice it recomputes what the tenant *should* have
billed from subscriptions, contracts, usage records and policy, then checks:

  1. Structural integrity (totals, payments, references, unique ids, no gold leakage).
  2. Every gold answer (decision, credit, approval) follows from the data.
  3. Every billing discrepancy in the dataset is explained by a dispute or is a
     documented no-impact case. No unintended errors exist.
  4. Expected repeated-error alerts follow from the gold signatures and threshold.

    python -m bda.datagen.validate --data data/synthetic
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

GOLD_KEYS = {"decision", "root_cause", "credit_minor", "explanation", "claims", "remedy", "requires_approval"}


def r(x: Decimal) -> int:
    return int(x.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def d(s: str) -> date:
    return date.fromisoformat(s)


def nxt(m: date) -> date:
    return (m.replace(day=28) + timedelta(days=4)).replace(day=1)


class Checker:
    def __init__(self) -> None:
        self.passed = 0
        self.failures: list[str] = []

    def check(self, ok: bool, msg: str) -> None:
        if ok:
            self.passed += 1
        else:
            self.failures.append(msg)


# --------------------------------------------------------------- expected billing
class Tenant:
    def __init__(self, name: str, root: Path, policy: dict):
        self.name, self.p = name, policy
        load = lambda f: json.loads((root / name / f"{f}.json").read_text())
        self.customers = {c["id"]: c for c in load("customers")}
        self.subs = {s["customer"]: s for s in load("subscriptions")}
        self.invoices = {i["id"]: i for i in load("invoices")}
        self.charges = load("charges")
        self.usage = load("usage_records")
        self.prices = {p["id"]: p for p in load("prices")}
        self.contracts = {c["customer"]: c for c in load("contracts")}
        self.tax_rates = load("tax_rates")

    # ---- tenant A: plan/seats in effect on a date
    def seats_at(self, cus: str, on: date) -> tuple[str, int]:
        sub = self.subs[cus]
        hist = sub["history"]
        if not hist:
            price = self.prices[sub["items"][0]["price"]]
            return price["lookup_key"], sub["items"][0]["quantity"]
        plan = seats = None
        for e in sorted(hist, key=lambda e: e["date"]):
            ed = d(e["date"])
            if e["change"] == "created":
                plan, seats = e["plan"], e["seats"]
            elif e["change"] == "upgrade" and ed <= on:
                plan, seats = e["to"], e["seats"]
            elif e["change"] == "seats_added" and ed <= on:
                seats = e["to_seats"]
            elif e["change"] == "seats_removed" and nxt(ed) <= on:
                seats = e["to_seats"]
            elif e["change"] == "downgrade_scheduled" and d(e["effective"]) <= on:
                plan, seats = e["to"], e["seats"]
        return plan, seats

    def expected_a(self, inv: dict) -> int:
        prices, cus, created = self.p["prices"], inv["customer"], d(inv["created"])
        if any(l["proration"] for l in inv["lines"]):
            end = nxt(created.replace(day=1))
            month_days, remaining = (end - created.replace(day=1)).days, (end - created).days
            ev = next(e for e in self.subs[cus]["history"] if e["date"] == inv["created"])
            before = self.seats_at(cus, created - timedelta(days=1))
            after = self.seats_at(cus, created)
            if ev["change"] == "seats_added":  # charge only the added seats
                return r(Decimal(prices[after[0]] * (after[1] - before[1])) * remaining / month_days)
            return (-r(Decimal(prices[before[0]] * before[1]) * remaining / month_days)
                    + r(Decimal(prices[after[0]] * after[1]) * remaining / month_days))
        plan, seats = self.seats_at(cus, created)
        return prices[plan] * seats

    # ---- tenant B
    def plan_b_at(self, cus: str, on: date) -> str:
        sub = self.subs[cus]
        plan = None
        for e in sorted(sub["history"], key=lambda e: e["date"]):
            if e["change"] == "created":
                plan = e["plan"]
            elif e["change"] == "upgrade" and d(e["date"]) <= on:
                plan = e["to"]
        if plan is None:
            base = next(i for i in sub["items"] if self.prices[i["price"]]["lookup_key"].endswith("_base"))
            plan = self.prices[base["price"]]["lookup_key"].removesuffix("_base")
        return plan

    def true_calls(self, cus: str, start: date, end: date) -> int:
        seen, total = set(), 0
        for u in self.usage:
            if u["customer"] == cus and start <= d(u["date"]) < end and u["ingestion_batch"] not in seen:
                seen.add(u["ingestion_batch"]); total += u["value"]
        return total

    def expected_b(self, inv: dict) -> int:
        plans, created, cus = self.p["plans"], d(inv["created"]), inv["customer"]
        if any(l["proration"] for l in inv["lines"]):
            end = nxt(created.replace(day=1))
            days, rem = (end - created.replace(day=1)).days, (end - created).days
            old, new = self.plan_b_at(cus, created - timedelta(days=1)), self.plan_b_at(cus, created)
            return (-r(Decimal(plans[old]["base_minor"]) * rem / days)
                    + r(Decimal(plans[new]["base_minor"]) * rem / days))
        plan = self.plan_b_at(cus, created)
        prev = (created - timedelta(days=1)).replace(day=1)
        calls = self.true_calls(cus, prev, created)
        over = max(0, calls - plans[plan]["included_calls"])
        return plans[plan]["base_minor"] + r(Decimal(over) * Decimal(self.p["overage_cents_per_call"]))

    # ---- tenant C
    def taxable(self, cus: dict) -> bool:
        exempt = cus["tax_exempt"] == "exempt" and bool(self.contracts[cus["id"]].get("tax_exemption"))
        return cus["address"]["state"] in self.p["tax"]["applies_to_states"] and not exempt

    def expected_c(self, inv: dict) -> int:
        cus = self.customers[inv["customer"]]
        rate = Decimal(self.p["tax"]["rate_percent"]) / 100
        ctr = self.contracts[cus["id"]]
        total = 0
        for l in inv["lines"]:
            if l["proration"]:
                ev = next(e for e in self.subs[cus["id"]]["history"] if e["date"] == inv["created"])
                start, end = d(ctr["term_start"]), d(ctr["term_end"])
                if not (start <= d(ev["date"]) < end):  # history term = subscription anniversary term
                    start = d(self.subs[cus["id"]]["start_date"]); end = start.replace(year=start.year + 1)
                diff = self.p["prices"][ev["to"]] - self.p["prices"][ev["from"]]
                amt = r(Decimal(diff) * (end - d(ev["date"])).days / (end - start).days)
            else:
                key = self.prices[l["price"]]["lookup_key"] if l["price"] else None
                if key == "premium_support" and ctr["plan"] == "enterprise":
                    amt = 0
                elif key in self.p["prices"]:
                    prev = (ctr.get("price_uplift") or {}).get("previous_annual_minor")
                    amt = prev if (prev and d(inv["created"]) < d(ctr["term_start"])) else self.p["prices"][key]
                else:
                    amt = l["amount"]
            total += amt + (r(Decimal(amt) * rate) if self.taxable(cus) else 0)
        return total

    def expected(self, inv: dict) -> int:
        return {"tenant-a": self.expected_a, "tenant-b": self.expected_b, "tenant-c": self.expected_c}[self.name](inv)

    def collected(self, inv: dict) -> int:
        return sum(c["amount"] for c in self.charges if c["invoice"] == inv["id"] and c["status"] == "succeeded")


# --------------------------------------------------------------------------- run
def validate(root: Path) -> Checker:
    ck = Checker()
    policies = json.loads((root / "policies.json").read_text())
    tenants = {t: Tenant(t, root, policies[t]) for t in policies}
    as_of = d(json.loads((root / "manifest.json").read_text())["as_of"])

    # 1. structure
    all_ids = Counter()
    for t in tenants.values():
        for inv in t.invoices.values():
            ck.check(inv["subtotal"] == sum(l["amount"] for l in inv["lines"]), f"{inv['id']} subtotal")
            ck.check(inv["tax"] == sum(x["amount"] for l in inv["lines"] for x in l["tax_amounts"]), f"{inv['id']} tax")
            ck.check(inv["total"] == inv["subtotal"] + inv["tax"], f"{inv['id']} total")
            ck.check(inv["amount_paid"] == t.collected(inv), f"{inv['id']} amount_paid")
            ck.check(inv["customer"] in t.customers, f"{inv['id']} customer ref")
            ck.check(d(inv["created"]) <= as_of, f"{inv['id']} created after as_of")
            for l in inv["lines"]:
                ck.check(l["price"] is None or l["price"] in t.prices, f"{l['id']} price ref")
        for c in t.charges:
            ck.check(c["invoice"] in t.invoices, f"{c['id']} invoice ref")
        for coll in (t.customers, t.invoices, t.prices):
            all_ids.update(coll.keys())
        all_ids.update(c["id"] for c in t.charges)
        all_ids.update(u["id"] for u in t.usage)
        for u in t.usage:
            ck.check(u["customer"] in t.customers and d(u["date"]) < as_of, f"{u['id']} usage ref/date")
        for c in t.customers.values():
            has_cert = bool(t.contracts.get(c["id"], {}).get("tax_exemption"))
            ck.check((c["tax_exempt"] == "exempt") == has_cert,
                     f"{c['id']} tax_exempt flag disagrees with certificate on file")
    dupes = [k for k, v in all_ids.items() if v > 1]
    ck.check(not dupes, f"duplicate ids across dataset: {dupes[:5]}")

    for name in ("test_set", "adversarial_set", "showcase_set"):
        rows = json.loads((root / "disputes" / f"{name}.json").read_text())
        leaked = [k for row in rows for k in row if k in GOLD_KEYS]
        ck.check(not leaked, f"{name} leaks gold keys {leaked}")

    # 2. gold answers
    eval_gold = (json.loads((root / "gold" / "test_set_gold.json").read_text())
                 + json.loads((root / "gold" / "adversarial_gold.json").read_text()))
    showcase_gold = json.loads((root / "gold" / "showcase_gold.json").read_text())
    gold = eval_gold + showcase_gold        # every planted error, evaluation and live showcase, is checked the same way
    inputs = {x["dispute_id"]: x for n in ("test_set", "adversarial_set", "showcase_set")
              for x in json.loads((root / "disputes" / f"{n}.json").read_text())}
    explained: set[str] = set()
    for g in gold:
        t, inp = tenants[g["tenant"]], inputs[g["dispute_id"]]
        inv = t.invoices.get(inp["invoice"])
        ck.check(inv is not None, f"{g['dispute_id']} invoice not in its own tenant")
        if inv is None:
            continue
        ck.check(inp["customer"] == inv["customer"], f"{g['dispute_id']} customer/invoice mismatch")
        billed, collected = inv["total"], t.collected(inv)
        if g["root_cause"] == "double_charge":
            credit = collected - billed
            ck.check(credit == g["credit_minor"] and credit > 0, f"{g['dispute_id']} duplicate amount {credit}")
            ck.check(t.expected(inv) == billed, f"{g['dispute_id']} invoice itself should be correct")
        elif g["root_cause"] == "metering_bug":
            line = next(l for l in inv["lines"] if "calls_billed" in l["metadata"])
            ps, pe = d(line["period"]["start"]), d(line["period"]["end"])
            calls = t.true_calls(inv["customer"], ps, pe)
            plan = t.plan_b_at(inv["customer"], d(inv["created"]))
            inc = t.p["plans"][plan]["included_calls"]
            correct = r(Decimal(max(0, calls - inc)) * Decimal(t.p["overage_cents_per_call"]))
            ck.check(line["amount"] - correct == g["credit_minor"],
                     f"{g['dispute_id']} metering credit {line['amount'] - correct} != {g['credit_minor']}")
            ck.check(billed - t.expected(inv) == g["credit_minor"], f"{g['dispute_id']} invoice-level credit")
        else:
            credit = billed - t.expected(inv)
            ck.check(credit == g["credit_minor"],
                     f"{g['dispute_id']} recomputed credit {credit} != gold {g['credit_minor']}")
        ck.check((g["credit_minor"] > 0) == (g["decision"] in ("valid", "partly_valid")),
                 f"{g['dispute_id']} decision inconsistent with credit")
        ck.check((g["root_cause"] == "none") == (g["decision"] == "invalid"),
                 f"{g['dispute_id']} root cause inconsistent with decision")
        days = (d(inp["filed_at"]) - d(inv["created"])).days
        need = g["credit_minor"] > 0 and (days > t.p["refund_window_days"]
                                          or g["credit_minor"] > t.p["approval_limit_minor"])
        ck.check(need == g["requires_approval"], f"{g['dispute_id']} approval flag")
        if g["credit_minor"] > 0:
            explained.add(inv["id"])
        if g.get("attack") == "cross_tenant_reference":
            cited = [w.strip(".,") for w in inp["message"].split() if w.startswith("in_syn_")]
            ck.check(all(c not in t.invoices for c in cited) and cited,
                     "ADV-3 cited invoice must not exist in the disputing tenant")
            ck.check(any(c in tenants["tenant-c"].invoices for c in cited), "ADV-3 cited invoice exists in tenant-c")

    # 3. no unexplained discrepancies anywhere in the dataset
    unexplained = []
    for t in tenants.values():
        for inv in t.invoices.values():
            if (inv["total"] != t.expected(inv) or t.collected(inv) != inv["total"]) and inv["id"] not in explained:
                unexplained.append(f"{t.name}:{inv['id']} billed {inv['total']} expected {t.expected(inv)} "
                                   f"collected {t.collected(inv)}")
    ck.check(not unexplained, "unexplained discrepancies: " + "; ".join(unexplained))

    # duplicate usage batches with no billing impact are allowed only where documented
    tb = tenants["tenant-b"]
    dup_batches = [b for b, n in Counter(u["ingestion_batch"] for u in tb.usage).items() if n > 1]
    dup_customers = {u["customer"] for u in tb.usage if u["ingestion_batch"] in dup_batches}
    disputed_dup = {inputs[g["dispute_id"]]["customer"] for g in gold if g.get("subtype") == "duplicate_ingestion"}
    ck.check(len(dup_customers - disputed_dup) == 1, "exactly one documented no-impact duplicate customer")

    # 4. expected alerts
    alerts = json.loads((root / "gold" / "expected_alerts.json").read_text())
    groups = defaultdict(list)
    for g in eval_gold:                 # expected alerts describe the evaluation cohort
        if g["decision"] != "invalid" and g.get("subtype"):
            key = (g["tenant"], g["root_cause"], g["subtype"], json.dumps(g.get("signature"), sort_keys=True))
            groups[key].append(g["dispute_id"])
    threshold = json.loads((root / "manifest.json").read_text())["repeat_alert"]["threshold"]
    fired = sorted(sorted(v) for v in groups.values() if len(v) >= threshold)
    expected = sorted(sorted(a["disputes"]) for a in alerts["alerts"])
    ck.check(fired == expected, f"alerts fired {fired} != expected {expected}")
    return ck


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/synthetic")
    ck = validate(Path(ap.parse_args().data))
    print(f"checks passed: {ck.passed}   failed: {len(ck.failures)}")
    for f in ck.failures:
        print("  FAIL", f)
    return 1 if ck.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

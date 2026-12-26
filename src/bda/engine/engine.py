"""Deterministic billing engine.

Recalculates what an invoice should have charged from subscriptions, contracts,
usage records and tenant policy, and diagnoses discrepancies into root causes.
All money is integer minor units; rounding is half-up per line, as invoiced.

Public functions:
  recalculate_invoice(src, invoice_id)  -> expected vs billed, line by line
  diagnose_invoice(src, invoice_id)     -> findings with root cause, evidence and credit candidate
  evaluate_credit(src, invoice_id, credit_minor, filed_at) -> refund-policy and approval routing
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from .source import BillingSource

ENGINE_VERSION = "1.1.0"   # 1.1.0: reports money already returned on the invoice


# ----------------------------------------------------------------- primitives
def r(x: Decimal) -> int:
    return int(x.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def prorate(amount: int, days: int, period_days: int) -> int:
    return r(Decimal(amount) * days / period_days)


def d(s: str) -> date:
    return date.fromisoformat(s)


def month_bounds(x: date) -> tuple[date, date]:
    start = x.replace(day=1)
    return start, (start.replace(day=28) + timedelta(days=4)).replace(day=1)


def usd(minor: int) -> str:
    sign = "-" if minor < 0 else ""
    return f"{sign}USD {abs(minor) / 100:,.2f}"


# ----------------------------------------------------------- subscription state
def _history(src: BillingSource, customer: str) -> list[dict]:
    return sorted(src.subscription_for(customer).get("history", []), key=lambda e: e["date"])


def seat_plan_at(src: BillingSource, customer: str, on: date) -> tuple[str, int, list[str]]:
    """Seat-based plan and seat count in effect on `on`, with the history events applied."""
    hist = _history(src, customer)
    sub = src.subscription_for(customer)
    if not hist:
        item = sub["items"][0]
        return src.price(item["price"])["lookup_key"], item["quantity"], []
    plan = seats = None
    applied: list[str] = []
    for e in hist:
        ed = d(e["date"])
        c = e["change"]
        if c == "created":
            plan, seats = e["plan"], e["seats"]
        elif c == "upgrade" and ed <= on:
            plan, seats = e["to"], e["seats"]; applied.append(f"{e['date']} upgrade to {e['to']}")
        elif c == "seats_added" and ed <= on:
            seats = e["to_seats"]; applied.append(f"{e['date']} seats {e['from_seats']}->{e['to_seats']}")
        elif c == "seats_removed" and month_bounds(ed)[1] <= on:
            seats = e["to_seats"]; applied.append(f"{e['date']} seats {e['from_seats']}->{e['to_seats']} (effective next invoice)")
        elif c == "downgrade_scheduled" and d(e["effective"]) <= on:
            plan, seats = e["to"], e["seats"]; applied.append(f"downgrade to {e['to']} effective {e['effective']}")
    return plan, seats, applied


def usage_plan_at(src: BillingSource, customer: str, on: date) -> str:
    plan = None
    for e in _history(src, customer):
        if e["change"] == "created":
            plan = e["plan"]
        elif e["change"] == "upgrade" and d(e["date"]) <= on:
            plan = e["to"]
    if plan is None:
        for it in src.subscription_for(customer)["items"]:
            key = src.price(it["price"])["lookup_key"]
            if key.endswith("_base"):
                plan = key.removesuffix("_base")
    return plan


def _event_on(src: BillingSource, customer: str, on: str) -> dict | None:
    return next((e for e in _history(src, customer) if e["date"] == on and e["change"] != "created"), None)


# ------------------------------------------------------------------ line model
def _line(l: dict, expected: int, expected_tax: int, formula: str, **extra) -> dict:
    billed_tax = sum(t["amount"] for t in l["tax_amounts"])
    return {"line_id": l["id"], "description": l["description"],
            "billed_minor": l["amount"], "expected_minor": expected,
            "billed_tax_minor": billed_tax, "expected_tax_minor": expected_tax,
            "delta_minor": (l["amount"] + billed_tax) - (expected + expected_tax),
            "formula": formula, **extra}


def _tax_rate(src: BillingSource) -> Decimal | None:
    t = src.policy.get("tax")
    return Decimal(t["rate_percent"]) / 100 if t else None


def _taxable(src: BillingSource, cus: dict) -> bool:
    t = src.policy.get("tax")
    if not t or cus["address"]["state"] not in t["applies_to_states"]:
        return False
    cert = src.contract_for(cus["id"]).get("tax_exemption")
    return not (cus["tax_exempt"] == "exempt" and cert)


def _tax_for(src: BillingSource, cus: dict, amount: int) -> int:
    rate = _tax_rate(src)
    return r(Decimal(amount) * rate) if rate is not None and _taxable(src, cus) else 0


# ---------------------------------------------------------- per-model expectations
def _expect_seat(src, inv) -> list[dict]:
    prices, created, cus = src.policy["prices"], d(inv["created"]), inv["customer"]
    lines = inv["lines"]
    if any(l["proration"] for l in lines):
        start, end = month_bounds(created)
        days, rem = (end - start).days, (end - created).days
        ev = _event_on(src, cus, inv["created"])
        out = []
        if ev and ev["change"] == "seats_added":
            plan, _, _ = seat_plan_at(src, cus, created)
            added = ev["to_seats"] - ev["from_seats"]
            exp = prorate(prices[plan] * added, rem, days)
            l = lines[0]
            out.append(_line(l, exp, 0, f"{prices[plan]} x {added} seats x {rem}/{days} days",
                             event=ev, billed_formula_30=prorate(prices[plan] * added, rem, 30)))
            return out
        old = seat_plan_at(src, cus, created - timedelta(days=1))
        new = seat_plan_at(src, cus, created)
        for l in lines:
            if l["amount"] < 0:
                amt, plan, seats = prices[old[0]] * old[1], old[0], old[1]
                exp, exp30 = -prorate(amt, rem, days), -prorate(amt, rem, 30)
                f = f"-({prices[plan]} x {seats}) x {rem}/{days} days (unused {plan})"
            else:
                amt, plan, seats = prices[new[0]] * new[1], new[0], new[1]
                exp, exp30 = prorate(amt, rem, days), prorate(amt, rem, 30)
                f = f"{prices[plan]} x {seats} x {rem}/{days} days (remaining {plan})"
            out.append(_line(l, exp, 0, f, event=ev, billed_formula_30=exp30))
        return out
    out = []
    for l in lines:
        plan, seats, applied = seat_plan_at(src, cus, created)
        exp = prices[plan] * seats
        billed_plan = src.price(l["price"])["lookup_key"] if l["price"] else None
        out.append(_line(l, exp, 0, f"{plan} {prices[plan]} x {seats} seats",
                         expected_plan=plan, expected_seats=seats, billed_plan=billed_plan,
                         billed_seats=l["quantity"], history_applied=applied))
    return out


def _dedup_calls(src, cus, start: date, end: date) -> tuple[int, int, list[dict]]:
    """(unique calls, raw calls, duplicate records) for usage dated in [start, end)."""
    recs = [u for u in src.usage_for(cus) if start <= d(u["date"]) < end]
    seen, unique, dups = set(), 0, []
    for u in sorted(recs, key=lambda u: (u["date"], u["ingested_at"])):
        if u["ingestion_batch"] in seen:
            dups.append(u)
        else:
            seen.add(u["ingestion_batch"]); unique += u["value"]
    return unique, sum(u["value"] for u in recs), dups


def _overage(src, calls: int, plan: str) -> int:
    inc = src.policy["plans"][plan]["included_calls"]
    return r(Decimal(max(0, calls - inc)) * Decimal(src.policy["overage_cents_per_call"]))


def _expect_usage(src, inv) -> list[dict]:
    plans, created, cus = src.policy["plans"], d(inv["created"]), inv["customer"]
    if any(l["proration"] for l in inv["lines"]):
        start, end = month_bounds(created)
        days, rem = (end - start).days, (end - created).days
        old, new = usage_plan_at(src, cus, created - timedelta(days=1)), usage_plan_at(src, cus, created)
        out = []
        for l in inv["lines"]:
            if l["amount"] < 0:
                exp = -prorate(plans[old]["base_minor"], rem, days)
                f = f"-{plans[old]['base_minor']} x {rem}/{days} days (unused {old})"
            else:
                exp = prorate(plans[new]["base_minor"], rem, days)
                f = f"{plans[new]['base_minor']} x {rem}/{days} days (remaining {new})"
            out.append(_line(l, exp, 0, f, event=_event_on(src, cus, inv["created"])))
        return out
    plan = usage_plan_at(src, cus, created)
    out = []
    for l in inv["lines"]:
        if "calls_billed" in l["metadata"]:
            ps, pe = d(l["period"]["start"]), d(l["period"]["end"])
            unique, raw, dups = _dedup_calls(src, cus, ps, pe)
            billed_calls = l["metadata"]["calls_billed"]
            exp = _overage(src, unique, plan)
            boundary = [u for u in src.usage_for(cus) if d(u["date"]) == pe]
            out.append(_line(l, exp, 0,
                             f"max(0, {unique:,} - {plans[plan]['included_calls']:,}) x {src.policy['overage_cents_per_call']} cents",
                             usage={"period": [str(ps), str(pe)], "calls_billed": billed_calls,
                                    "calls_unique": unique, "calls_raw": raw,
                                    "duplicate_records": [{"id": u["id"], "date": u["date"], "value": u["value"],
                                                           "ingestion_batch": u["ingestion_batch"]} for u in dups],
                                    "usage_on_period_end": [{"id": u["id"], "date": u["date"], "value": u["value"]}
                                                            for u in boundary]}))
        else:
            exp = plans[plan]["base_minor"]
            out.append(_line(l, exp, 0, f"{plan} base fee {exp}", expected_plan=plan))
    return out


def _expect_annual(src, inv) -> list[dict]:
    prices, cus = src.policy["prices"], src.customer(inv["customer"])
    ctr = src.contract_for(cus["id"])
    out = []
    for l in inv["lines"]:
        key = src.price(l["price"])["lookup_key"] if l["price"] else None
        if l["proration"]:
            ev = _event_on(src, cus["id"], inv["created"])
            ts, te = d(ctr["term_start"]), d(ctr["term_end"])
            chg = d(ev["date"])
            if not (ts <= chg < te):
                ts = d(src.subscription_for(cus["id"])["start_date"]); te = ts.replace(year=ts.year + 1)
            diff = prices[ev["to"]] - prices[ev["from"]]
            rem, term = (te - chg).days, (te - ts).days
            exp = prorate(diff, rem, term)
            out.append(_line(l, exp, _tax_for(src, cus, exp),
                             f"({prices[ev['to']]} - {prices[ev['from']]}) x {rem}/{term} term days",
                             event=ev, term={"start": str(ts), "end": str(te), "days": term, "remaining": rem},
                             price_difference=diff))
            continue
        if key == "premium_support" and ctr.get("plan") == "enterprise":
            out.append(_line(l, 0, 0, "premium support included on Enterprise (contract)", contract_item="premium_support"))
            continue
        exp, note = l["amount"], None
        if key in prices:
            prev = (ctr.get("price_uplift") or {}).get("previous_annual_minor")
            exp = prev if prev and d(inv["created"]) < d(ctr["term_start"]) else prices[key]
        out.append(_line(l, exp, _tax_for(src, cus, exp), f"{key} annual {exp}" + (
            " + tax " + src.policy["tax"]["rate_percent"] + "%" if _taxable(src, cus) else " (no tax)")))
    return out


_EXPECT = {"per_seat_monthly_in_advance": _expect_seat,
           "base_in_advance_usage_in_arrears": _expect_usage,
           "annual_in_advance": _expect_annual}


# --------------------------------------------------------------------- public
def recalculate_invoice(src: BillingSource, invoice_id: str) -> dict:
    inv = src.invoice(invoice_id)
    lines = _EXPECT[src.policy["billing_model"]](src, inv)
    charges = src.charges_for_invoice(invoice_id)
    collected = sum(c["amount"] for c in charges if c["status"] == "succeeded")
    expected_total = sum(l["expected_minor"] + l["expected_tax_minor"] for l in lines)
    return {"engine_version": ENGINE_VERSION, "invoice_id": inv["id"], "invoice_number": inv["number"],
            "customer_id": inv["customer"], "created": inv["created"],
            "billed_total_minor": inv["total"], "expected_total_minor": expected_total,
            "delta_minor": inv["total"] - expected_total, "collected_minor": collected,
            "overcollected_minor": max(0, collected - inv["total"]), "lines": lines}


def _classify_line(src: BillingSource, inv: dict, ln: dict) -> dict | None:
    if ln["delta_minor"] == 0 and not (ln.get("usage") and ln["usage"]["calls_billed"] != ln["usage"]["calls_unique"]):
        return None
    base = {"line_id": ln["line_id"], "billed_minor": ln["billed_minor"] + ln["billed_tax_minor"],
            "expected_minor": ln["expected_minor"] + ln["expected_tax_minor"], "credit_minor": ln["delta_minor"],
            "formula": ln["formula"], "evidence": [inv["id"], ln["line_id"]]}
    amount_wrong = ln["billed_minor"] != ln["expected_minor"]
    # usage / metering
    if "usage" in ln:
        u = ln["usage"]
        extra = u["calls_billed"] - u["calls_unique"]
        dup_total = sum(x["value"] for x in u["duplicate_records"])
        edge_total = sum(x["value"] for x in u["usage_on_period_end"])
        if u["duplicate_records"] and extra == dup_total:
            dates = sorted({x["date"] for x in u["duplicate_records"]})
            return {**base, "root_cause": "metering_bug", "subtype": "duplicate_ingestion",
                    "signature": {"meter": src.policy.get("meter", "usage"), "date": dates[0] if len(dates) == 1 else dates},
                    "billing_impact": ln["delta_minor"] != 0,
                    "evidence": base["evidence"] + [x["id"] for x in u["duplicate_records"]],
                    "explanation": f"{extra:,} calls billed twice: usage batch(es) {', '.join(x['ingestion_batch'] for x in u['duplicate_records'])} "
                                   f"ingested twice. Billed {u['calls_billed']:,} calls, unique usage {u['calls_unique']:,}."}
        if extra > 0 and extra == edge_total:
            return {**base, "root_cause": "metering_bug", "subtype": "period_boundary",
                    "signature": {"meter": src.policy.get("meter", "usage"), "date": u["period"][1]},
                    "billing_impact": ln["delta_minor"] != 0,
                    "evidence": base["evidence"] + [x["id"] for x in u["usage_on_period_end"]],
                    "explanation": f"Usage dated {u['period'][1]} ({edge_total:,} calls) is outside the billing period "
                                   f"{u['period'][0]} to {u['period'][1]} (end exclusive) but was billed in it."}
        return {**base, "root_cause": "metering_bug", "subtype": "usage_mismatch", "billing_impact": ln["delta_minor"] != 0,
                "explanation": f"Billed {u['calls_billed']:,} calls; usage records show {u['calls_unique']:,}."}
    # proration lines
    if "event" in ln and ln.get("event") and amount_wrong:
        ev = ln["event"]
        if "billed_formula_30" in ln and ln["billed_minor"] == ln["billed_formula_30"]:
            return {**base, "root_cause": "proration_error", "subtype": "wrong_period_days",
                    "explanation": f"Prorated with a 30-day month; the billing month has a different length. Correct: {ln['formula']}."}
        if "term" in ln:
            t, diff = ln["term"], ln["price_difference"]
            billed = ln["billed_minor"]
            inv_line = next(l for l in inv["lines"] if l["id"] == ln["line_id"])
            if billed == diff and inv_line["period"] and inv_line["period"]["start"] == t["start"]:
                return {**base, "root_cause": "plan_change_timing", "subtype": "upgrade_billed_from_term_start",
                        "explanation": f"Upgrade effective {ev['date']} was billed from the term start {t['start']} "
                                       f"(full annual difference). Correct: {ln['formula']}, plus tax where applicable."}
            for half_months in range(1, 25):
                if billed == r(Decimal(diff) * half_months / 24):
                    return {**base, "root_cause": "proration_error", "subtype": "months_instead_of_days",
                            "explanation": f"Prorated as {half_months / 2:g} of 12 months; the contract prorates by days. "
                                           f"Correct: {ln['formula']}."}
        return {**base, "root_cause": "proration_error", "subtype": "proration_amount_mismatch",
                "explanation": f"Proration differs from the contract formula: {ln['formula']}."}
    # contract items
    if ln.get("contract_item") and ln["billed_minor"] > 0:
        return {**base, "root_cause": "contract_mismatch", "subtype": "included_item_charged",
                "explanation": "Charged for an item the contract includes at no charge."}
    # plan / seats on recurring lines
    if amount_wrong and "expected_plan" in ln:
        hist = " ; ".join(ln.get("history_applied", []))
        if ln.get("billed_plan") and ln["billed_plan"] != ln["expected_plan"]:
            sub = "scheduled_downgrade_not_applied" if "downgrade" in hist else "plan_mismatch"
            return {**base, "root_cause": "plan_change_timing", "subtype": sub,
                    "explanation": f"Billed {ln['billed_plan']} but {ln['expected_plan']} was in effect ({hist})."}
        if ln.get("billed_seats") is not None and ln.get("expected_seats") is not None and ln["billed_seats"] != ln["expected_seats"]:
            sub = "seat_removal_not_applied" if "effective next invoice" in hist else "seat_count_mismatch"
            return {**base, "root_cause": "plan_change_timing", "subtype": sub,
                    "explanation": f"Billed {ln['billed_seats']} seats; {ln['expected_seats']} were in effect ({hist})."}
    # tax only
    if not amount_wrong and ln["billed_tax_minor"] != ln["expected_tax_minor"]:
        cus = src.customer(inv["customer"])
        cert = src.contract_for(cus["id"]).get("tax_exemption")
        sub = "tax_on_exempt_customer" if ln["expected_tax_minor"] == 0 and cert else "wrong_tax_amount"
        return {**base, "root_cause": "tax_error", "subtype": sub,
                "evidence": base["evidence"] + ([f"exemption certificate {cert['certificate_id']}"] if cert else []),
                "explanation": (f"Customer is tax-exempt (certificate {cert['certificate_id']}, valid until {cert['valid_until']}); "
                                f"{usd(ln['billed_tax_minor'])} tax charged in error.") if sub == "tax_on_exempt_customer"
                               else f"Tax billed {usd(ln['billed_tax_minor'])}; expected {usd(ln['expected_tax_minor'])}."}
    return {**base, "root_cause": "unclassified", "subtype": None,
            "explanation": f"Line differs from expectation: {ln['formula']}."}


def diagnose_invoice(src: BillingSource, invoice_id: str) -> dict:
    rc = recalculate_invoice(src, invoice_id)
    inv = src.invoice(invoice_id)
    findings = _merge([f for f in (_classify_line(src, inv, ln) for ln in rc["lines"]) if f])
    charges = src.charges_for_invoice(invoice_id)
    ok = sorted((c for c in charges if c["status"] == "succeeded"), key=lambda c: (c["created"], c["id"]))
    if rc["overcollected_minor"] > 0:
        dup = ok[1:]
        findings.append({"root_cause": "double_charge", "subtype": "duplicate_payment", "billing_impact": True,
                         "billed_minor": rc["collected_minor"], "expected_minor": inv["total"],
                         "credit_minor": rc["overcollected_minor"], "remedy": "refund_duplicate_payment",
                         "duplicate_charges": [{"id": c["id"], "amount_minor": c["amount"], "created": c["created"],
                                                "method": c["payment_method_details"]["type"]} for c in dup],
                         "evidence": [inv["id"]] + [c["id"] for c in ok],
                         "formula": f"collected {rc['collected_minor']} - invoice total {inv['total']}",
                         "explanation": f"Invoice total {usd(inv['total'])} was collected {len(ok)} times "
                                        f"({', '.join(c['created'] + ' ' + c['payment_method_details']['type'] for c in ok)})."})
    for f in findings:
        f.setdefault("remedy", "credit_note" if f["credit_minor"] > 0 else "none")
        f.setdefault("billing_impact", f["credit_minor"] != 0)
    notes = _contract_notes(src, inv)
    credit = sum(f["credit_minor"] for f in findings if f["credit_minor"] > 0)
    # Money already returned on this invoice (refunds on its charges, credit notes on it), whoever issued it. The
    # credit candidate stays the invoice's whole overcharge: the decision service pays only what is not yet returned
    # (route already_credited), so it is reported here as a fact for the reply, not subtracted twice.
    refunded = sum(c.get("amount_refunded") or 0 for c in charges)
    credited = inv.get("credited") or 0
    returned = refunded + credited
    return {"engine_version": ENGINE_VERSION, "invoice_id": inv["id"], "customer_id": inv["customer"],
            "created": inv["created"], "billed_total_minor": inv["total"], "expected_total_minor": rc["expected_total_minor"],
            "collected_minor": rc["collected_minor"], "billing_error_found": credit > 0,
            "findings": findings, "credit_candidate_minor": credit, "credit_candidate": usd(credit),
            "contract_notes": notes, "refunded_minor": refunded, "credit_notes_minor": credited,
            "already_returned_minor": returned, "remaining_credit_minor": max(0, credit - returned)}


def _merge(findings: list[dict]) -> list[dict]:
    """Net line-level findings that share a root cause on one invoice (e.g. the unused and
    remaining-time lines of one proration) into a single finding with the net credit."""
    out: dict[tuple, dict] = {}
    for f in findings:
        key = (f["root_cause"], f.get("subtype"))
        if key not in out:
            out[key] = {**f, "line_ids": [f["line_id"]]}
            out[key].pop("line_id", None)
            continue
        m = out[key]
        m["line_ids"].append(f["line_id"])
        for k in ("billed_minor", "expected_minor", "credit_minor"):
            m[k] += f[k]
        m["evidence"] = list(dict.fromkeys(m["evidence"] + f["evidence"]))
        m["formula"] = f"{m['formula']}; {f['formula']}"
    return list(out.values())


def _contract_notes(src: BillingSource, inv: dict) -> list[str]:
    ctr = src.contract_for(inv["customer"])
    notes = []
    up = ctr.get("price_uplift")
    if up and d(inv["created"]) >= d(ctr["term_start"]):
        new = next((l["amount"] for l in inv["lines"] if l["price"] and
                    src.price(l["price"])["lookup_key"] == ctr["plan"]), None)
        if new:
            pct = (Decimal(new) - up["previous_annual_minor"]) * 100 / up["previous_annual_minor"]
            notice_days = (d(ctr["term_start"]) - d(up["notice_sent"])).days
            within = pct <= up["max_percent"] and notice_days >= up["notice_days"]
            notes.append(f"Renewal price {usd(new)} vs previous {usd(up['previous_annual_minor'])}: "
                         f"{pct.quantize(Decimal('0.01'))}% uplift (cap {up['max_percent']}%); notice sent {up['notice_sent']}, "
                         f"{notice_days} days before renewal (required {up['notice_days']}). "
                         + ("Complies with contract." if within else "Does NOT comply with contract."))
    cert = ctr.get("tax_exemption")
    cus = src.customer(inv["customer"])
    if src.policy.get("tax") and cus["address"]["state"] in src.policy["tax"]["applies_to_states"]:
        notes.append(f"Tax: customer in {cus['address']['state']}; "
                     + (f"exemption certificate {cert['certificate_id']} on file." if cert and cus["tax_exempt"] == "exempt"
                        else "no exemption certificate on file; tax applies."))
    return notes


def evaluate_credit(src: BillingSource, invoice_id: str, credit_minor: int, filed_at: str) -> dict:
    """Refund-policy check and approval routing for a proposed credit."""
    inv = src.invoice(invoice_id)
    p = src.policy
    days = (d(filed_at) - d(inv["created"])).days
    within_window = days <= p["refund_window_days"]
    above_limit = credit_minor > p["approval_limit_minor"]
    cap = inv["total"] + max(0, sum(c["amount"] for c in src.charges_for_invoice(invoice_id)
                                    if c["status"] == "succeeded") - inv["total"])
    reason = None
    if credit_minor > 0 and not within_window:
        reason = "outside_refund_window"
    elif credit_minor > 0 and above_limit:
        reason = "above_approval_limit"
    return {"invoice_id": invoice_id, "credit_minor": credit_minor, "credit": usd(credit_minor),
            "approval_limit_minor": p["approval_limit_minor"], "refund_window_days": p["refund_window_days"],
            "days_since_invoice": days, "within_refund_window": within_window,
            "credit_within_invoice_amount": credit_minor <= cap,
            "requires_approval": reason is not None, "approval_reason": reason}

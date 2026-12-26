"""Stripe-backed billing source and credit writer.

StripeBillingSource implements the same interface as JsonBillingSource, so the
engine, the MCP server and the agents are unchanged. Billing records (customers,
prices, invoices with their items, tax lines, payments) come from the tenant's
Stripe sandbox through a READ-ONLY restricted key. Usage records, subscription
change history and contracts come from the tenant's own systems.

Ids exposed to agents are Stripe ids (cus_, in_, ii_, ch_, price_). Original
business dates come from metadata (bda_created), because Stripe stamps creation time.

StripeCreditWriter issues credit notes and refunds with the tenant's separate
WRITE key, with Stripe idempotency keys. Only the backend decision service holds it.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import stripe

from .source import NotFound

TTL_SECONDS = 60


def _iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()


def _num(v: str):
    try:
        return int(v)
    except (TypeError, ValueError):
        return v


class _Obj(dict):
    """Plain-dict snapshot of a Stripe object with attribute access. stripe>=15 StripeObjects are not
    dicts (no .get), so every fetched object is converted once, at the boundary."""
    def __getattr__(self, k):
        return _wrap(self.get(k))


def _wrap(v):
    if isinstance(v, dict):
        return _Obj(v)
    if isinstance(v, list):
        return [_wrap(x) for x in v]
    return v


class StripeBillingSource:
    def __init__(self, tenant: str, policy: dict, read_key: str, system_root: Path):
        if not read_key.startswith(("rk_test_", "sk_test_")):
            raise ValueError(f"{tenant}: refusing a non-test Stripe key")
        self.tenant, self.policy = tenant, policy
        self._client = stripe.StripeClient(read_key, max_network_retries=2)
        self._sys = Path(system_root) / tenant
        self._lock = threading.Lock()
        self._loaded_at = 0.0
        self._snap: dict = {}

    # ------------------------------------------------------------- snapshot
    def _all(self, svc, params=None):
        return [_wrap(o.to_dict()) for o in svc.list(params={"limit": 100, **(params or {})}).auto_paging_iter()]

    def _snapshot(self) -> dict:
        with self._lock:
            if time.time() - self._loaded_at < TTL_SECONDS and self._snap:
                return self._snap
            v = self._client.v1
            prices = self._all(v.prices)
            customers = self._all(v.customers)
            invoices = [i for i in self._all(v.invoices) if i.status in ("open", "paid")]
            items = self._all(v.invoice_items)
            pis = self._all(v.payment_intents, {"expand": ["data.latest_charge"]})

            by_bda_price = {p.metadata.get("bda_id"): p for p in prices}
            by_plan = {p.metadata.get("plan_key"): p.id for p in prices}
            cus_map = {c.metadata.get("bda_id"): c.id for c in customers}

            cust = {}
            for c in customers:
                cust[c.id] = {"id": c.id, "name": c.name, "address": {"state": (c.address or {}).get("state"),
                                                                       "country": (c.address or {}).get("country")},
                              "tax_exempt": c.tax_exempt,
                              "metadata": {k: v for k, v in (c.metadata or {}).items() if k != "bda_id"}}

            tax_by_parent: dict[str, list] = {}
            charge_items: dict[str, list] = {}
            for it in items:
                md = it.metadata or {}
                if md.get("kind") == "tax":
                    tax_by_parent.setdefault(md["parent_bda_id"], []).append(
                        {"tax_rate": md.get("tax_rate"), "amount": it.amount})
                else:
                    charge_items.setdefault(it.invoice, []).append(it)

            invs = {}
            for inv in invoices:
                lines = []
                for it in sorted(charge_items.get(inv.id, []), key=lambda x: x.metadata.get("bda_id", "")):
                    md = it.metadata or {}
                    lines.append({
                        "id": it.id, "description": it.description, "amount": it.amount,
                        "price": by_plan.get(md.get("price_key")) if md.get("price_key") else None,
                        "quantity": _num(md["quantity"]) if "quantity" in md else None,
                        "unit_amount": _num(md["unit_amount"]) if "unit_amount" in md else None,
                        "unit_amount_decimal": md.get("unit_amount_decimal"),
                        "proration": md.get("proration") == "true",
                        "period": ({"start": _iso(it.period.start), "end": _iso(it.period.end)}
                                   if it.period and it.period.start != it.period.end else None),
                        "tax_amounts": tax_by_parent.get(md.get("bda_id"), []),
                        "metadata": {k[2:]: _num(v) for k, v in md.items() if k.startswith("m_")},
                    })
                subtotal = sum(l["amount"] for l in lines)
                tax = sum(t["amount"] for l in lines for t in l["tax_amounts"])
                invs[inv.id] = {"id": inv.id, "number": inv.number, "customer": inv.customer,
                                "subscription": None, "created": inv.metadata.get("bda_created") or _iso(inv.created),
                                "currency": inv.currency, "lines": lines, "subtotal": subtotal, "tax": tax,
                                "total": inv.total, "amount_paid": inv.amount_paid, "status": inv.status,
                                "credited": (inv.post_payment_credit_notes_amount or 0)
                                            + (inv.pre_payment_credit_notes_amount or 0),
                                "description": inv.description}

            charges = []
            for pi in pis:
                ch = pi.latest_charge
                if not ch or pi.status != "succeeded" or "invoice" not in (pi.metadata or {}):
                    continue
                pmd = ch.payment_method_details
                kind = pmd.type if pmd else None
                card = getattr(pmd, "card", None) if pmd else None
                charges.append({"id": ch.id, "customer": pi.customer, "invoice": pi.metadata["invoice"],
                                "amount": ch.amount, "currency": ch.currency, "status": ch.status,
                                "created": pi.metadata.get("bda_created") or _iso(ch.created),
                                "payment_method_details": {"type": kind, kind: {"brand": getattr(card, "brand", None),
                                                                                 "last4": getattr(card, "last4", None)}}
                                if kind else {}, "refunded": ch.refunded, "amount_refunded": ch.amount_refunded})

            # tenant's own systems, re-keyed to Stripe ids
            load = lambda n: json.loads((self._sys / f"{n}.json").read_text())
            subs = {}
            for s in load("subscriptions"):
                cid = cus_map.get(s["customer"])
                if cid:
                    subs[cid] = {**s, "customer": cid, "items": [
                        {**i, "price": by_bda_price[i["price"]].id} for i in s["items"]]}
            contracts = {cus_map[c["customer"]]: {**c, "customer": cus_map[c["customer"]]}
                         for c in load("contracts") if c["customer"] in cus_map}
            usage = [{**u, "customer": cus_map[u["customer"]]} for u in load("usage_records") if u["customer"] in cus_map]

            self._snap = {"customers": cust, "invoices": invs, "charges": charges, "subs": subs,
                          "contracts": contracts, "usage": usage, "tax_rates": load("tax_rates"),
                          "prices": {p.id: {"id": p.id, "lookup_key": p.metadata.get("plan_key"),
                                            "unit_amount": p.unit_amount,
                                            "unit_amount_decimal": str(p.unit_amount_decimal) if p.unit_amount_decimal else None}
                                     for p in prices}}
            self._loaded_at = time.time()
            return self._snap

    # ------------------------------------------------------------ interface
    def _get(self, coll: str, key: str, kind: str) -> dict:
        try:
            return self._snapshot()[coll][key]
        except KeyError:
            raise NotFound(f"No such {kind}: '{key}'") from None

    def customer(self, customer_id):
        return self._get("customers", customer_id, "customer")

    def customers(self):
        return sorted(self._snapshot()["customers"].values(), key=lambda c: c["id"])

    def subscription_for(self, customer_id):
        self.customer(customer_id)
        return self._get("subs", customer_id, "subscription for customer")

    def invoice(self, invoice_id):
        return self._get("invoices", invoice_id, "invoice")

    def invoices_for(self, customer_id):
        self.customer(customer_id)
        return sorted((i for i in self._snapshot()["invoices"].values() if i["customer"] == customer_id),
                      key=lambda i: (i["created"], i["id"]))

    def charges_for_invoice(self, invoice_id):
        self.invoice(invoice_id)
        return [c for c in self._snapshot()["charges"] if c["invoice"] == invoice_id]

    def charges_for(self, customer_id):
        self.customer(customer_id)
        return [c for c in self._snapshot()["charges"] if c["customer"] == customer_id]

    def usage_for(self, customer_id):
        self.customer(customer_id)
        return [u for u in self._snapshot()["usage"] if u["customer"] == customer_id]

    def price(self, price_id):
        return self._get("prices", price_id, "price")

    def prices(self):
        return list(self._snapshot()["prices"].values())

    def contract_for(self, customer_id):
        self.customer(customer_id)
        return self._snapshot()["contracts"].get(customer_id, {})

    def tax_rates(self):
        return list(self._snapshot()["tax_rates"])


class StripeCreditWriter:
    """Issues money movements with the tenant's write-scoped key. Backend only.

    Stripe is the record of truth for money already moved. Stripe idempotency keys expire after 24 hours and each
    orchestrator run has its own decision store, so before issuing the service asks this writer whether a movement
    for the dispute already exists, and computes the per-invoice cap from what Stripe has already credited.
    """

    def __init__(self, write_key: str):
        if not write_key.startswith(("rk_test_", "sk_test_")):
            raise ValueError("refusing a non-test Stripe key")
        self._c = stripe.StripeClient(write_key, max_network_retries=2)

    @staticmethod
    def _md(o) -> dict:
        return (o.to_dict().get("metadata") or {}) if o is not None else {}

    def find_existing(self, dispute_prefix: str, invoice_id: str, charge_id: str | None) -> str | None:
        """Id of a non-void credit note or non-failed refund already issued for this dispute, else None."""
        for cn in self._c.v1.credit_notes.list(params={"invoice": invoice_id, "limit": 100}).auto_paging_iter():
            if cn.status != "void" and self._md(cn).get("idempotency_key", "").startswith(dispute_prefix):
                return cn.id
        if charge_id:
            for r in self._c.v1.refunds.list(params={"charge": charge_id, "limit": 100}).auto_paging_iter():
                if r.status not in ("failed", "canceled") and self._md(r).get("idempotency_key", "").startswith(dispute_prefix):
                    return r.id
        return None

    def credited_on_invoice(self, tenant: str, invoice_id: str) -> int:
        """Credit notes on the invoice plus refunds this system issued against it (refund metadata carries the invoice)."""
        total = sum(cn.amount for cn in self._c.v1.credit_notes.list(params={"invoice": invoice_id, "limit": 100})
                    .auto_paging_iter() if cn.status != "void")
        for r in self._c.v1.refunds.list(params={"limit": 100}).auto_paging_iter():
            md = self._md(r)
            if md.get("bda_invoice") == invoice_id and r.status not in ("failed", "canceled"):
                total += r.amount
        return total

    def credit_note(self, invoice_id, amount_minor, memo, idempotency_key, dispute_id=None):
        cn = self._c.v1.credit_notes.create(params={
            "invoice": invoice_id, "credit_amount": amount_minor, "memo": memo[:500],
            "lines": [{"type": "custom_line_item", "description": memo[:500], "quantity": 1, "unit_amount": amount_minor}],
            "metadata": {"idempotency_key": idempotency_key, "bda_dispute": dispute_id or "", "bda_invoice": invoice_id}},
            options={"idempotency_key": idempotency_key})
        return cn.id

    def refund(self, charge_id, amount_minor, memo, idempotency_key, dispute_id=None, invoice_id=None):
        re = self._c.v1.refunds.create(params={
            "charge": charge_id, "amount": amount_minor, "reason": "duplicate",
            "metadata": {"idempotency_key": idempotency_key, "memo": memo[:450], "bda_dispute": dispute_id or "",
                         "bda_invoice": invoice_id or ""}},
            options={"idempotency_key": idempotency_key})
        return re.id

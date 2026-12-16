"""Load the synthetic billing dataset into one Stripe sandbox per tenant.

What goes into Stripe (the tenant's billing records):
  products and prices (lookup_key = plan key), customers, invoices whose lines are
  explicit invoice items exactly as the tenant's rating system produced them (planted
  errors included), tax as explicit lines linked to their parent line, and every payment
  as a card PaymentIntent linked to its invoice (so duplicate payments are real charges).
What stays in the tenant's own systems: usage records, subscription change history and
contracts (Stripe can't hold back-dated usage, and real subscriptions would bill on
their own schedule).

Stripe stamps objects with today's date; original dates are kept in metadata
(bda_created) and in line periods. Resumable: every created object is recorded in
data/stripe/<tenant>_map.json and skipped on re-run.

    python scripts/stripe_seed.py [tenant-a tenant-b tenant-c]
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

import stripe

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "synthetic"
OUT = ROOT / "data" / "stripe"
TEST_PM = {"visa": "pm_card_visa", "mastercard": "pm_card_mastercard", "amex": "pm_card_amex",
           "discover": "pm_card_discover"}


def load_env() -> None:
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def ts(d: str) -> int:
    return int(datetime.combine(date.fromisoformat(d), datetime.min.time(), tzinfo=timezone.utc).timestamp())


class Seeder:
    def __init__(self, tenant: str, key: str):
        if not key.startswith("sk_test_"):
            raise SystemExit(f"{tenant}: secret key must be a test-mode sk_test_ key")
        self.t, self.c = tenant, stripe.StripeClient(key)
        self.map_path = OUT / f"{tenant}_map.json"
        self.map = json.loads(self.map_path.read_text()) if self.map_path.exists() else {}
        self.load = lambda n: json.loads((DATA / tenant / f"{n}.json").read_text())

    def save(self):
        OUT.mkdir(parents=True, exist_ok=True)
        self.map_path.write_text(json.dumps(self.map, indent=1, sort_keys=True) + "\n")

    def once(self, bda_id: str, fn):
        if bda_id not in self.map:
            self.map[bda_id] = fn().id
            self.save()
        return self.map[bda_id]

    def run(self):
        acct = self.c.v1.accounts.retrieve_current() if hasattr(self.c.v1.accounts, "retrieve_current") else None
        print(f"{self.t}: seeding sandbox {getattr(acct, 'id', '')}")
        prices = {p["id"]: p for p in self.load("prices")}
        products = {p["id"]: p for p in self.load("products")}
        for p in prices.values():
            prod = self.once(p["product"], lambda p=p: self.c.v1.products.create(params={
                "name": products[p["product"]]["name"], "metadata": {"bda_id": p["product"]}}))
            params = {"product": prod, "currency": p["currency"], "lookup_key": f"{self.t}:{p['lookup_key']}",
                      "nickname": p["nickname"], "metadata": {"bda_id": p["id"], "plan_key": p["lookup_key"],
                                                              "interval": p["recurring"]["interval"]}}
            if p["unit_amount"] is not None:
                params["unit_amount"] = p["unit_amount"]
            else:
                params["unit_amount_decimal"] = p["unit_amount_decimal"]
            self.once(p["id"], lambda params=params: self.c.v1.prices.create(params=params))

        for cus in self.load("customers"):
            card = cus["invoice_settings"]["default_payment_method"]["card"]["brand"]
            sid = self.once(cus["id"], lambda cus=cus: self.c.v1.customers.create(params={
                "name": cus["name"], "email": cus["email"], "address": {"country": "US", "state": cus["address"]["state"]},
                "tax_exempt": cus["tax_exempt"], "metadata": {"bda_id": cus["id"], **cus.get("metadata", {})}}))
            pm_key = f"pm:{cus['id']}"
            if pm_key not in self.map:
                pm = self.c.v1.payment_methods.attach(TEST_PM.get(card, "pm_card_visa"), params={"customer": sid})
                self.map[pm_key] = pm.id; self.save()

        charges = self.load("charges")
        for inv in self.load("invoices"):
            self.invoice(inv, [c for c in charges if c["invoice"] == inv["id"]])
        print(f"{self.t}: done, {len(self.map)} objects mapped")

    def invoice(self, inv: dict, pays: list[dict]):
        if f"paid:{inv['id']}" in self.map:
            return
        cus = self.map[inv["customer"]]
        sid = self.once(inv["id"], lambda: self.c.v1.invoices.create(params={
            "customer": cus, "auto_advance": False, "collection_method": "charge_automatically",
            "pending_invoice_items_behavior": "exclude", "currency": inv["currency"],
            **({"description": inv["description"]} if inv.get("description") else {}),
            "metadata": {"bda_id": inv["id"], "bda_created": inv["created"], "bda_number": inv["number"]}}))
        prices = {p["id"]: p["lookup_key"] for p in self.load("prices")}
        for l in inv["lines"]:
            md = {"bda_id": l["id"], "kind": "charge", "price_key": prices.get(l["price"], ""),
                  "proration": str(l["proration"]).lower()}
            if l["quantity"] is not None:
                md["quantity"] = str(l["quantity"])
            if l["unit_amount"] is not None:
                md["unit_amount"] = str(l["unit_amount"])
            if l["unit_amount_decimal"]:
                md["unit_amount_decimal"] = l["unit_amount_decimal"]
            for k, v in l["metadata"].items():
                md[f"m_{k}"] = str(v)
            period = {"start": ts(l["period"]["start"]), "end": ts(l["period"]["end"])} if l["period"] else None
            self.once(l["id"], lambda l=l, md=md, period=period: self.c.v1.invoice_items.create(params={
                "customer": cus, "invoice": sid, "amount": l["amount"], "currency": inv["currency"],
                "description": l["description"], "metadata": md, **({"period": period} if period else {})}))
            for i, tx in enumerate(l["tax_amounts"]):
                self.once(f"tax:{l['id']}:{i}", lambda tx=tx, l=l: self.c.v1.invoice_items.create(params={
                    "customer": cus, "invoice": sid, "amount": tx["amount"], "currency": inv["currency"],
                    "description": f"Sales tax ({tx['tax_rate']}) on: {l['description']}",
                    "metadata": {"kind": "tax", "parent_bda_id": l["id"], "tax_rate": tx["tax_rate"]}}))
        if f"final:{inv['id']}" not in self.map:
            f = self.c.v1.invoices.finalize_invoice(sid, params={"auto_advance": False})
            self.map[f"final:{inv['id']}"] = f.number; self.save()
        for p in pays:
            pm = self.map[f"pm:{inv['customer']}"]
            self.once(p["id"], lambda p=p: self.c.v1.payment_intents.create(params={
                "amount": p["amount"], "currency": p["currency"], "customer": cus, "payment_method": pm,
                "confirm": True, "off_session": True, "description": f"Payment for invoice {inv['number']}",
                "metadata": {"bda_id": p["id"], "invoice": sid, "bda_created": p["created"],
                             "original_method": p["payment_method_details"]["type"]}}))
        if pays:
            self.c.v1.invoices.pay(sid, params={"paid_out_of_band": True})
        self.map[f"paid:{inv['id']}"] = True
        self.save()


def main() -> int:
    load_env()
    tenants = sys.argv[1:] or ["tenant-a", "tenant-b", "tenant-c"]
    for t in tenants:
        key = os.environ.get(f"STRIPE_TENANT_{t[-1].upper()}_SECRET_KEY", "")
        if not key:
            print(f"{t}: STRIPE_TENANT_{t[-1].upper()}_SECRET_KEY is empty"); return 2
        t0 = time.time()
        Seeder(t, key).run()
        print(f"{t}: {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

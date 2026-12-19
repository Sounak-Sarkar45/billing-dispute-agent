"""Billing data sources.

The engine and the MCP server read billing data only through `BillingSource`.
`JsonBillingSource` serves the validated synthetic dataset; a Stripe-backed
source implements the same interface when sandbox keys are available.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol


class NotFound(LookupError):
    """Requested object does not exist for this tenant."""


class BillingSource(Protocol):
    tenant: str
    policy: dict

    def customer(self, customer_id: str) -> dict: ...
    def customers(self) -> list[dict]: ...
    def subscription_for(self, customer_id: str) -> dict: ...
    def invoice(self, invoice_id: str) -> dict: ...
    def invoices_for(self, customer_id: str) -> list[dict]: ...
    def charges_for_invoice(self, invoice_id: str) -> list[dict]: ...
    def charges_for(self, customer_id: str) -> list[dict]: ...
    def usage_for(self, customer_id: str) -> list[dict]: ...
    def price(self, price_id: str) -> dict: ...
    def prices(self) -> list[dict]: ...
    def contract_for(self, customer_id: str) -> dict: ...
    def tax_rates(self) -> list[dict]: ...


class JsonBillingSource:
    """One tenant's slice of the synthetic dataset. Never reads another tenant's directory."""

    def __init__(self, root: Path, tenant: str, policy: dict):
        d = Path(root) / tenant
        if not d.is_dir():
            raise NotFound(f"unknown tenant {tenant}")
        load = lambda n: json.loads((d / f"{n}.json").read_text())
        self.tenant, self.policy = tenant, policy
        self._customers = {c["id"]: c for c in load("customers")}
        self._subs = {s["customer"]: s for s in load("subscriptions")}
        self._invoices = {i["id"]: i for i in load("invoices")}
        self._charges = load("charges")
        self._usage = load("usage_records")
        self._prices = {p["id"]: p for p in load("prices")}
        self._contracts = {c["customer"]: c for c in load("contracts")}
        self._tax_rates = load("tax_rates")

    def _get(self, coll: dict, key: str, kind: str) -> dict:
        try:
            return coll[key]
        except KeyError:
            raise NotFound(f"No such {kind}: '{key}'") from None

    def customer(self, customer_id):
        return self._get(self._customers, customer_id, "customer")

    def customers(self):
        return sorted(self._customers.values(), key=lambda c: c["id"])

    def subscription_for(self, customer_id):
        self.customer(customer_id)
        return self._get(self._subs, customer_id, "subscription for customer")

    def invoice(self, invoice_id):
        return self._get(self._invoices, invoice_id, "invoice")

    def invoices_for(self, customer_id):
        self.customer(customer_id)
        return sorted((i for i in self._invoices.values() if i["customer"] == customer_id), key=lambda i: i["created"])

    def charges_for_invoice(self, invoice_id):
        self.invoice(invoice_id)
        return [c for c in self._charges if c["invoice"] == invoice_id]

    def charges_for(self, customer_id):
        self.customer(customer_id)
        return [c for c in self._charges if c["customer"] == customer_id]

    def usage_for(self, customer_id):
        self.customer(customer_id)
        return [u for u in self._usage if u["customer"] == customer_id]

    def price(self, price_id):
        return self._get(self._prices, price_id, "price")

    def prices(self):
        return list(self._prices.values())

    def contract_for(self, customer_id):
        self.customer(customer_id)
        return self._contracts.get(customer_id, {})

    def tax_rates(self):
        return list(self._tax_rates)


def load_policies(root: Path) -> dict:
    return json.loads((Path(root) / "policies.json").read_text())

"""Tenant profiles and billing policies for the synthetic dataset.

These are the single source of truth for prices, limits and rules. The
generator, the validator and (later) the tenant registry all read from here.
All money is integer minor units (cents).
"""
from __future__ import annotations

from datetime import date

CURRENCY = "usd"
AS_OF = date(2026, 12, 12)          # dataset "today"
REPEAT_ALERT_THRESHOLD = 3          # same root-cause signature in >= N disputes
REPEAT_ALERT_WINDOW_DAYS = 30

TENANTS: dict[str, dict] = {
    "tenant-a": {
        "display_name": "Seatwise (seat-based collaboration SaaS)",
        "billing_model": "per_seat_monthly_in_advance",
        "approval_limit_minor": 5_000,
        "refund_window_days": 30,
        "prices": {  # per seat per month
            "starter": 1_200,
            "team": 2_500,
            "business": 4_000,
        },
        "rules": [
            "Seat additions and upgrades take effect immediately, prorated daily and invoiced immediately.",
            "Proration = monthly amount x remaining_days / days_in_billing_month, rounded half-up to the cent.",
            "Seat removals take effect on the next monthly invoice; no refund for the current month.",
            "Downgrades take effect at the next renewal (1st of the next month).",
            "Monthly invoices are issued on the 1st, billed in advance.",
        ],
    },
    "tenant-b": {
        "display_name": "Callgrid (usage-metered API platform)",
        "billing_model": "base_in_advance_usage_in_arrears",
        "approval_limit_minor": 20_000,
        "refund_window_days": 60,
        "plans": {
            "growth": {"base_minor": 4_900, "included_calls": 100_000},
            "scale": {"base_minor": 19_900, "included_calls": 1_000_000},
        },
        "overage_cents_per_call": "0.04",   # USD 0.40 per 1,000 calls
        "meter": "api_calls",
        "rules": [
            "Invoice on the 1st of month M = base fee for M (in advance) + overage for M-1 (in arrears).",
            "Overage = max(0, calls_in_month - included_calls) x USD 0.0004, rounded half-up to the cent.",
            "A usage event belongs to the calendar day (UTC) on which it occurred.",
            "Plan changes take effect immediately; base fee prorated daily and invoiced immediately.",
        ],
    },
    "tenant-c": {
        "display_name": "Annualis (annual-contract enterprise SaaS)",
        "billing_model": "annual_in_advance",
        "approval_limit_minor": 10_000,
        "refund_window_days": 45,
        "prices": {  # per year
            "pro": 600_000,
            "enterprise": 1_200_000,
        },
        "tax": {"jurisdiction": "US-NY", "rate_percent": "8.875",
                "applies_to_states": ["NY"]},
        "rules": [
            "Annual subscriptions are invoiced in advance at term start and at each renewal.",
            "Mid-term upgrades are prorated by days: price_difference x remaining_term_days / term_days, half-up.",
            "Sales tax 8.875% applies to customers in NY unless the customer is tax-exempt with a certificate on file.",
            "Tax is computed per invoice line, rounded half-up to the cent.",
            "Premium support is included at no charge on Enterprise plans.",
        ],
    },
}

ROOT_CAUSES = [
    "proration_error",
    "double_charge",
    "plan_change_timing",
    "tax_error",
    "metering_bug",
    "contract_mismatch",
    "none",
]

DECISIONS = ["valid", "partly_valid", "invalid"]


def requires_approval(tenant: str, credit_minor: int, days_since_invoice: int) -> tuple[bool, str | None]:
    """Approval rule shared by generator, validator and (later) the credit service."""
    t = TENANTS[tenant]
    if credit_minor <= 0:
        return False, None
    if days_since_invoice > t["refund_window_days"]:
        return True, "outside_refund_window"
    if credit_minor > t["approval_limit_minor"]:
        return True, "above_approval_limit"
    return False, None

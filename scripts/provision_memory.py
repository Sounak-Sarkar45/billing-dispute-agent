"""One memory store per tenant holding its refund policy. Control plane only.

Anthropic rejects memory-store writes from sandboxed environments (HTTP 403,
PLATFORM_VERIFICATION V6), so run this OUTSIDE any sandbox: your terminal now,
the backend on Cloud Run later. Policy text is generated from
data/synthetic/policies.json, the source of truth. Re-running updates the
policy memory in place, creating a new memory version (audit trail).

    python scripts/provision_memory.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import anthropic

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "config" / "tenant_resources.json"


def load_env() -> None:
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def policy_doc(tenant: str, p: dict) -> str:
    rules = "\n".join(f"- {r}" for r in p["rules"])
    return f"""# Refund and approval policy: {p['display_name']} ({tenant})

## Credits
- A credit corrects a billing error and equals the amount over-billed. Never credit more than was over-billed.
- A double charge is remedied by refunding the duplicate payment.
- No goodwill credits are issued by this process.

## Approval
- Approval limit: USD {p['approval_limit_minor'] / 100:,.2f}. A credit ABOVE this amount needs a person's approval.
  A credit exactly equal to the limit does not.
- Refund window: {p['refund_window_days']} days from the invoice date to the dispute date.
  A credit for a dispute filed after the window needs a person's approval, whatever the amount.
- When approval is needed, tell the customer the credit is pending a final review. Do not promise it.

## Billing rules
{rules}
"""


# v13: was "Read before deciding any credit", which sent agents hunting for policy file names; the
# check_credit_policy tool applies this same policy.
DESC = "Refund and approval policy for {tenant}, for reference. check_credit_policy applies it."


def main() -> int:
    load_env()
    pol = json.loads((ROOT / "data/synthetic/policies.json").read_text())
    res = json.loads(RES.read_text()) if RES.exists() else {}
    client = anthropic.Anthropic()
    for tenant in sorted(pol):
        r = res.setdefault(tenant, {})
        doc = policy_doc(tenant, pol[tenant])
        if "memory_store_id" not in r:
            s = client.beta.memory_stores.create(
                name=f"policy-{tenant}",
                description=DESC.format(tenant=tenant))
            m = client.beta.memory_stores.memories.create(s.id, path="/refund_policy.md", content=doc)
            r.update(memory_store_id=s.id, policy_memory_id=m.id)
            print(f"{tenant}: memory store {s.id} created")
        else:
            client.beta.memory_stores.memories.update(r["policy_memory_id"], memory_store_id=r["memory_store_id"],
                                                      content=doc)
            print(f"{tenant}: policy memory updated (new version)")
            try:
                client.beta.memory_stores.update(r["memory_store_id"], description=DESC.format(tenant=tenant))
                print(f"{tenant}: memory store description updated")
            except Exception as e:      # older SDK or API without store updates: the session instructions still apply
                print(f"{tenant}: memory store description not updated ({type(e).__name__}: {e})")
    RES.write_text(json.dumps(res, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

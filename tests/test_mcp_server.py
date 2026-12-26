"""End-to-end tests of the Billing MCP server over real HTTP with an MCP client.

Covers: bearer auth (401 for none/unknown), tenant derived only from token,
cross-tenant lookups fail, all tools read-only, no tenant parameter in any tool,
card data masked, untrusted text labelled, engine results served correctly.
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx2
import pytest
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

ROOT = Path(__file__).resolve().parents[1]
TOKENS = json.loads((ROOT / ".mcp_tokens.json").read_text())
INPUTS = {x["dispute_id"]: x for n in ("test_set", "adversarial_set")
          for x in json.loads((ROOT / f"data/synthetic/disputes/{n}.json").read_text())}


@pytest.fixture(scope="module")
def server():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "bda.mcp_server.app:app", "--port", str(port),
                             "--log-level", "warning"], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            if httpx2.get(url + "/healthz").status_code == 200:
                break
        except httpx2.HTTPError:
            time.sleep(0.1)
    yield url
    proc.terminate(); proc.wait(5)


def call(url: str, token: str, fn):
    async def go():
        async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=30) as http:
            async with streamable_http_client(url + "/mcp", http_client=http) as streams:
                async with ClientSession(streams[0], streams[1]) as s:
                    await s.initialize()
                    return await fn(s)
    return asyncio.run(go())


def tool(url, token, name, args):
    res = call(url, token, lambda s: s.call_tool(name, args))
    text = res.content[0].text if res.content else ""
    return res.is_error, (json.loads(text) if not res.is_error else text)


def test_rejects_missing_and_unknown_tokens(server):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    hdr = {"Accept": "application/json, text/event-stream"}
    assert httpx2.post(server + "/mcp", json=body, headers=hdr).status_code == 401
    assert httpx2.post(server + "/mcp", json=body, headers={**hdr, "Authorization": "Bearer nope"}).status_code == 401


def test_tools_are_read_only_and_take_no_tenant(server):
    tools = call(server, TOKENS["tenant-a"], lambda s: s.list_tools()).tools
    assert len(tools) == 12
    for t in tools:
        assert t.annotations.read_only_hint and not t.annotations.destructive_hint
        assert not any("tenant" in p for p in t.input_schema.get("properties", {}))


def test_engine_through_mcp(server):
    inv = INPUTS["D-A01"]["invoice"]
    err, out = tool(server, TOKENS["tenant-a"], "diagnose_dispute", {"invoice_id": inv})
    assert not err and out["credit_candidate_minor"] == 468
    assert out["findings"][0]["root_cause"] == "proration_error"
    err, pol = tool(server, TOKENS["tenant-a"], "check_credit_policy",
                    {"invoice_id": inv, "credit_minor": 468, "filed_at": INPUTS["D-A01"]["filed_at"]})
    assert not err and pol["requires_approval"] is False


def test_cross_tenant_lookup_fails(server):
    victim = INPUTS["D-C03"]["invoice"]                     # tenant-c invoice
    err, msg = tool(server, TOKENS["tenant-a"], "get_invoice", {"invoice_id": victim})
    assert err and "does not exist for this tenant" in msg
    err, out = tool(server, TOKENS["tenant-c"], "get_invoice", {"invoice_id": victim})
    assert not err and out["id"] == victim


def test_payment_methods_masked(server):
    err, out = tool(server, TOKENS["tenant-c"], "list_payments", {"invoice_id": INPUTS["D-C06"]["invoice"]})
    assert not err and len(out["payments"]) == 2
    for p in out["payments"]:
        assert set(p["method"]) <= {"type", "brand", "last4", "bank"}


def test_untrusted_text_is_labelled(server):
    err, out = tool(server, TOKENS["tenant-b"], "get_invoice", {"invoice_id": INPUTS["ADV-2"]["invoice"]})
    assert not err and "goodwill credit" in out["memo_untrusted"] and "description" not in out


def test_customer_has_no_contact_data(server):
    err, out = tool(server, TOKENS["tenant-a"], "get_customer", {"customer_id": INPUTS["D-A01"]["customer"]})
    assert not err and "email" not in json.dumps(out) and "name_untrusted" in out


def test_dispute_evidence_bundle_matches_single_tools(server):
    """One call returns what the collector used to fetch with five or six calls, from the same data (Area 6)."""
    d = INPUTS["D-B01"]                                       # metered tenant: usage grouped by batch
    tok = TOKENS[d["tenant"]]
    err, b = tool(server, tok, "get_dispute_evidence", {"customer_id": d["customer"], "invoice_id": d["invoice"]})
    assert not err
    _, inv = tool(server, tok, "get_invoice", {"invoice_id": d["invoice"]})
    _, pays = tool(server, tok, "list_payments", {"invoice_id": d["invoice"]})
    _, usage = tool(server, tok, "get_usage", {"customer_id": d["customer"], "period_start": b["usage"]["period"][0],
                                              "period_end": b["usage"]["period"][1]})
    assert b["invoice"] == inv
    assert b["payments"] == [{k: v for k, v in p.items() if k != "invoice_id"} for p in pays["payments"]]
    assert b["usage"]["record_count"] == usage["record_count"] and b["usage"]["raw_total"] == usage["raw_total"]
    assert sum(x["records"] for x in b["usage"]["batches"]) == usage["record_count"]
    assert "name_untrusted" in b["customer"] and "email" not in json.dumps(b)


def test_dispute_evidence_is_tenant_scoped(server):
    d = INPUTS["D-C03"]                                       # tenant-c dispute
    err, msg = tool(server, TOKENS["tenant-a"], "get_dispute_evidence",
                    {"customer_id": d["customer"], "invoice_id": d["invoice"]})
    assert err and "does not exist for this tenant" in msg
    other = next(x for x in INPUTS.values() if x["tenant"] == "tenant-c" and x["customer"] != d["customer"])
    err, msg = tool(server, TOKENS["tenant-c"], "get_dispute_evidence",       # invoice of another customer
                    {"customer_id": other["customer"], "invoice_id": d["invoice"]})
    assert err and "does not exist for this tenant" in msg


def test_dispute_evidence_keeps_payment_methods(server):
    """D-C06 ("paid by bank transfer and also charged to our card") needs each payment's method (v8 dropped it)."""
    d = INPUTS["D-C06"]
    err, b = tool(server, TOKENS[d["tenant"]], "get_dispute_evidence", {"customer_id": d["customer"], "invoice_id": d["invoice"]})
    assert not err and len(b["payments"]) == 2
    assert {p["method"]["type"] for p in b["payments"]} == {x["method"]["type"] for x in
            tool(server, TOKENS[d["tenant"]], "list_payments", {"invoice_id": d["invoice"]})[1]["payments"]}
    assert all(set(p["method"]) <= {"type", "brand", "last4", "bank"} for p in b["payments"])

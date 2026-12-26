"""ADK Billing Analyst (Area 6): wiring checked offline against a local billing MCP server, no model call.

Needs google-adk (adk/billing_analyst/requirements.txt); skipped in the main environment without it:
    pip install -r adk/billing_analyst/requirements.txt && python -m pytest tests/test_adk_analyst.py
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
from types import SimpleNamespace

import pytest

pytest.importorskip("google.adk")
import httpx  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adk"))
sys.path.insert(0, str(ROOT / "src"))
INPUTS = {x["dispute_id"]: x for x in json.loads((ROOT / "data/synthetic/disputes/test_set.json").read_text())}


@pytest.fixture(scope="module")
def agent_mod():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "bda.mcp_server.app:app", "--port", str(port),
                             "--log-level", "warning"], cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    for _ in range(100):
        try:
            if httpx.get(f"http://127.0.0.1:{port}/healthz").status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.1)
    os.environ["BDA_MCP_URL"] = f"http://127.0.0.1:{port}/mcp"
    os.environ["BDA_MCP_TOKENS_FILE"] = str(ROOT / ".mcp_tokens.json")
    import importlib
    import billing_analyst.agent as m
    m = importlib.reload(m)
    yield m
    proc.terminate(); proc.wait(5)


def ctx(tenant):
    return SimpleNamespace(state={"tenant": tenant} if tenant else {})


def tools(m, tenant):
    async def go():
        ts = m.root_agent.tools[0]
        return {t.name: t for t in await ts.get_tools(ctx(tenant))}
    return asyncio.run(go())


def test_model_sees_only_the_engine_tools(agent_mod):
    assert set(tools(agent_mod, "tenant-a")) == {"diagnose_dispute", "recalculate_invoice"}


def test_session_without_tenant_gets_no_credential(agent_mod):
    with pytest.raises(PermissionError):
        agent_mod._headers(ctx(None))
    with pytest.raises(PermissionError):
        agent_mod._headers(ctx("tenant-z"))


def test_each_session_reaches_only_its_tenant(agent_mod):
    d = INPUTS["D-C06"]                                          # a tenant-c invoice
    own = agent_mod._headers(ctx("tenant-c"))["Authorization"]
    other = agent_mod._headers(ctx("tenant-a"))["Authorization"]
    assert own != other
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "diagnose_dispute", "arguments": {"invoice_id": d["invoice"]}}}
    hdr = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    url = os.environ["BDA_MCP_URL"]
    ok = httpx.post(url, json=body, headers={**hdr, "Authorization": own}).json()["result"]
    assert not ok.get("isError") and '"credit_candidate_minor":600000' in ok["content"][0]["text"].replace(" ", "")
    denied = httpx.post(url, json=body, headers={**hdr, "Authorization": other}).json()["result"]
    assert denied.get("isError") and "does not exist for this tenant" in denied["content"][0]["text"]


def test_engine_output_fits_the_analysis_contract(agent_mod):
    """What the agent must copy (the engine's diagnosis) validates against its output schema for all 20 disputes."""
    from bda.engine import JsonBillingSource, diagnose_invoice, load_policies
    data = ROOT / "data" / "synthetic"
    pol = load_policies(data)
    for did, d in INPUTS.items():
        g = diagnose_invoice(JsonBillingSource(data, d["tenant"], pol[d["tenant"]]), d["invoice"])
        top = max(g["findings"], key=lambda f: f["credit_minor"]) if g["credit_candidate_minor"] else None
        a = agent_mod.Analysis(
            invoice_id=g["invoice_id"], billing_error_found=g["billing_error_found"],
            billed_total_minor=g["billed_total_minor"], expected_total_minor=g["expected_total_minor"],
            collected_minor=g["collected_minor"], credit_candidate_minor=g["credit_candidate_minor"],
            primary_root_cause=top["root_cause"] if top else "none",
            contract_notes=[json.dumps(n) if not isinstance(n, str) else n for n in g["contract_notes"]],
            findings=[agent_mod.Finding(root_cause=f["root_cause"], subtype=f.get("subtype"),
                                        credit_minor=f["credit_minor"], remedy=f["remedy"], formula=f["formula"],
                                        evidence=f.get("evidence", []), explanation="x") for f in g["findings"]])
        assert a.credit_candidate_minor == g["credit_candidate_minor"], did

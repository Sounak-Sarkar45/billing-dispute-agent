"""Deletes the ADK Billing Analyst from Agent Runtime after the comparison (Area 6), so nothing keeps running.

    python scripts/adk_teardown.py              # lists, then deletes, every agent named bda-billing-analyst
"""
from __future__ import annotations

import sys
from pathlib import Path

import vertexai

ROOT = Path(__file__).resolve().parents[1]
ENV = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().splitlines() if "=" in l and not l.startswith("#"))
client = vertexai.Client(project=ENV["GCP_PROJECT_ID"].strip(), location=ENV["GCP_REGION"].strip())
found = [e for e in client.agent_engines.list() if getattr(e.api_resource, "display_name", "") == "bda-billing-analyst"]
for e in found:
    print("deleting", e.api_resource.name)
    client.agent_engines.delete(name=e.api_resource.name, force=True)
print(f"deleted {len(found)} agent(s)")
sys.exit(0)

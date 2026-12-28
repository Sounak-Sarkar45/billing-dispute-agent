# Billing Dispute Agent

A multi-tenant SaaS billing dispute agent on Claude Managed Agents: a lead agent with three specialists and a grader reads a customer's dispute, checks it against Stripe (plans, usage, payments, tax), and either credits the customer, asks a person to approve, or explains why the bill is right. Money moves only in code, after the agents, from the billing engine's amount.

Four front ends run on the same agent and tenants: a REST API (with Freshdesk and signed webhooks), a support console, an in-app widget, and Slack approvals.

## Layout

| Path | What |
|---|---|
| `src/bda/engine/` | Billing engine: recomputes what each invoice should have been (dataset or Stripe) |
| `src/bda/orchestrator/`, `src/bda/runner/` | Managed Agents sessions; hosted runner and event hub |
| `src/bda/decisions/` | Decision service (the only code that moves money), SQLite and PostgreSQL stores, schema with row-level security |
| `src/bda/api/` | FastAPI service: REST API, console, widget, demo pages, Slack interactions |
| `src/bda/integrations/` | Freshdesk, Slack, webhooks |
| `src/bda/web/` | Console (React + Vite), widget, demo host page |
| `src/bda/mcp_server/` | Billing MCP server the agents use (read-only Stripe per tenant) |
| `src/bda/agents/` | Agent definitions (lead, specialists, grader) |
| `data/synthetic/` | Generated tenants, evaluation and showcase disputes, expected answers |
| `scripts/` | Provisioning, deploys, live showcase, screenshots |
| `tests/` | 155 tests (SQLite and PostgreSQL) |
| `docs/` | PIP area documents, build log, daily log |
| `runs/` | Recorded agent runs and live showcase reports |

## Demo from Windows (no WSL)

The services run in Google Cloud; to drive the panel demo from a Windows laptop see [docs/WINDOWS_DEMO.md](docs/WINDOWS_DEMO.md):
`powershell -ExecutionPolicy Bypass -File scripts\windows_demo.ps1 setup`, then `console`, `walkthrough`, `demo`.

## Setup (Linux, macOS, or Windows via WSL)

On Windows use WSL (`wsl --install -d Ubuntu`) and clone inside the Linux home, not under `/mnt/c`.

```bash
git clone <this repo> && cd billing-dispute-agent
python3.13 -m venv .venv && source .venv/bin/activate      # or: uv venv -p 3.13 .venv
pip install -r requirements-runner.txt -r requirements-api.txt -r requirements-mcp.txt
export PYTHONPATH=src
```

Secrets are never committed. Copy them from the machine that holds them (USB or another direct transfer, not email or chat):

- `.env` (template: `.env.example`): Anthropic, Stripe sandbox keys, Neon, Freshdesk, Slack, server secret, widget keys
- `.frontends_credentials.json`: API keys and desk accounts, written by `scripts/provision_api.py`
- `.mcp_tokens.json`: billing MCP server tokens

## Run

```bash
sudo apt install -y postgresql && source scripts/test_postgres.sh start   # disposable test database (Ubuntu/WSL)
python -m pytest -q                                                       # 155 passed

python scripts/provision_api.py                 # schema, tenants, keys, desk accounts, widget keys
./scripts/deploy_mcp.sh --stripe                # billing MCP server to Cloud Run (needs gcloud)
./scripts/deploy_api.sh                         # dispute API + console + widget to Cloud Run
python scripts/live_showcase.py                 # 12 live scenarios across tenants and front ends
python scripts/capture_screens.py               # screenshots (needs playwright)
```

Deploys need the Google Cloud CLI signed in to the project (`gcloud auth login`, `gcloud config set project <project id>`).

## Documents

- `docs/phase1/`: Area 1 architecture, tenancy and threat model
- `docs/area3/`: dispute logic and evaluation
- `docs/area4/`: tenant isolation tests
- `docs/area5/`: four front ends, live showcase, screenshots
- `docs/BUILD_LOG.md`: every decision and fix, in order

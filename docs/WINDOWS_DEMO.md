# Running the demo from Windows

The dispute API, console, widget and billing MCP server run in Google Cloud. A Windows machine only drives the demo, so it needs Python, the repository and three secret files. No WSL, Docker or database.

## 1. Install (once)

1. **Git for Windows:** https://git-scm.com/download/win (defaults are fine).
2. **Python 3.11 or newer:** https://www.python.org/downloads/ and tick **Add python.exe to PATH** on the first screen.
3. Open **PowerShell** (Start → type `PowerShell`).

## 2. Get the project

```powershell
cd $HOME\Documents
git clone https://github.com/Sounak-Sarkar45/billing-dispute-agent.git
cd billing-dispute-agent
```

Already cloned? Update it instead: `cd $HOME\Documents\billing-dispute-agent; git pull`

## 3. Copy the three secret files from the Mac

From the Mac's `~/Documents/PIP/billing-dispute-agent`, copy these into the Windows `billing-dispute-agent` folder **by USB stick** (never by email or chat):

- `.env`
- `.frontends_credentials.json`
- `.mcp_tokens.json`

They start with a dot, so on the Mac press **Cmd + Shift + .** in Finder to see them. They are git-ignored and never leave these two machines.

## 4. Set up

```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows_demo.ps1 setup
```

This creates `.venv`, installs the packages, and checks the secret files and both cloud services. Every line should say **OK**. If a service says unreachable, wait a minute (Cloud Run starts on the first request) and run `... windows_demo.ps1 check`.

## 5. The demo, in order

| Step | Command (prefix: `powershell -ExecutionPolicy Bypass -File scripts\windows_demo.ps1`) | What the panel sees |
|---|---|---|
| 1. Open the console | `console`, pick an account; its password goes to the clipboard | The support console in the browser. `support@…` files disputes; `ops@…` approves |
| 2. Panel files a dispute | (in the console, or a widget page `/demo/tenant-a`) | Status moves to decided in about a minute; reply, note and timeline appear |
| 3. Walkthrough of that dispute | `walkthrough dsp_xxxxxxxx tenant-a` (the dispute number from the console, and its tenant) | Every agent step with tokens and cost, the grader, validator and decision |
| 4. Failure demos | `demo cross-tenant`, `demo injection`, `demo over-limit` | Each prints **Held.** The over-limit one waits while you approve or reject the card in Slack |
| Backup if the network is slow | `recorded` | Walkthrough of the recorded dispute D-C01 (no network needed) |

Tenants: `tenant-a` is Seatwise (seat plans), `tenant-b` Callgrid (metered usage), `tenant-c` Annualis (annual plans with tax).

## 6. Notes

- **Cost:** each dispute is about 1.5 cents of Anthropic credit; the three demos together about 5 cents.
- **Over-limit demo:** it files D-B03 (USD 240 against a USD 200 limit). **Reject** the card in rehearsals so it stays uncredited for the day; approve it only in front of the panel.
- **Tests:** `... windows_demo.ps1 tests` runs the engine, validator and walkthrough tests (79). The full suite (227) needs the server stack and PostgreSQL; run it on the Mac.
- **If PowerShell blocks the script:** the `-ExecutionPolicy Bypass` prefix allows it for that one run only; nothing is changed system-wide.

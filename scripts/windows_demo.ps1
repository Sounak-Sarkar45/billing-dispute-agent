<#
Billing Dispute Agent: run the panel demo from Windows (PowerShell, no WSL needed).

The services themselves run in Google Cloud (dispute API, console, widget, billing MCP server); this machine only drives
the demo. Run from the repository folder:

    powershell -ExecutionPolicy Bypass -File scripts\windows_demo.ps1 setup        # once: venv, packages, checks
    powershell -ExecutionPolicy Bypass -File scripts\windows_demo.ps1 check        # services up, secrets present
    powershell -ExecutionPolicy Bypass -File scripts\windows_demo.ps1 console      # open the console, password to clipboard
    powershell -ExecutionPolicy Bypass -File scripts\windows_demo.ps1 walkthrough dsp_xxxx tenant-a
    powershell -ExecutionPolicy Bypass -File scripts\windows_demo.ps1 recorded     # walkthrough of recorded dispute D-C01
    powershell -ExecutionPolicy Bypass -File scripts\windows_demo.ps1 demos        # all three failure demos (~5 cents)
    powershell -ExecutionPolicy Bypass -File scripts\windows_demo.ps1 demo injection   # one of: cross-tenant, injection, over-limit
    powershell -ExecutionPolicy Bypass -File scripts\windows_demo.ps1 tests        # engine, validator and walkthrough tests

Needs, in the repository folder, the three git-ignored files copied from the Mac by USB (never by email or chat):
.env, .frontends_credentials.json, .mcp_tokens.json. Prints no secret values.
#>
param(
    [Parameter(Position = 0)][string]$Command = "help",
    [Parameter(Position = 1)][string]$Arg1 = "",
    [Parameter(Position = 2)][string]$Arg2 = ""
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Api = "https://bda-api-2qhub6z6ea-el.a.run.app"
$Mcp = "https://bda-billing-mcp-2qhub6z6ea-el.a.run.app"
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$env:PYTHONPATH = "src"
$env:PYTHONUTF8 = "1"          # the scripts print and write UTF-8 (arrows, quotes); Windows defaults to cp1252
$env:PYTHONIOENCODING = "utf-8"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

function Say($t) { Write-Host $t -ForegroundColor Cyan }
function Ok($t) { Write-Host "  OK   $t" -ForegroundColor Green }
function Bad($t) { Write-Host "  FAIL $t" -ForegroundColor Red; $script:failed = $true }

function Find-BasePython {
    # returns the command as an array: the program, then its arguments (e.g. "py", "-3.12")
    foreach ($candidate in "py -3.13", "py -3.12", "py -3.11", "python") {
        $c = $candidate -split " "
        $rest = @($c | Select-Object -Skip 1)
        try {
            $v = & $c[0] @rest -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
            if ($LASTEXITCODE -eq 0 -and $v -and [version]$v -ge [version]"3.11") { return , $c }
        } catch {}
    }
    throw "Python 3.11 or newer not found. Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH')."
}

function Check-Secrets {
    foreach ($f in ".env", ".frontends_credentials.json", ".mcp_tokens.json") {
        if (Test-Path $f) { Ok "$f present" } else { Bad "$f missing: copy it from the Mac's project folder by USB" }
    }
    if (Test-Path ".env") {
        if (Select-String -Path ".env" -Pattern "^ANTHROPIC_API_KEY=.+" -Quiet) { Ok "ANTHROPIC_API_KEY set (value not shown)" }
        else { Bad "ANTHROPIC_API_KEY missing in .env (needed for walkthroughs)" }
    }
}

function Check-Services {
    foreach ($u in "$Api/healthz", "$Mcp/healthz") {
        try {
            $r = Invoke-WebRequest -Uri $u -UseBasicParsing -TimeoutSec 60
            if ($r.StatusCode -eq 200) { Ok "$u" } else { Bad "$u answered $($r.StatusCode)" }
        } catch { Bad "$u unreachable ($($_.Exception.Message)); Cloud Run may be starting, try again in a minute" }
    }
}

function Need-Venv { if (-not (Test-Path $Py)) { throw "Run 'setup' first." } }

switch ($Command) {
    "setup" {
        Say "1/4 Python"
        $base = Find-BasePython
        Ok ("using " + ($base -join " "))
        Say "2/4 Virtual environment (.venv)"
        $baseRest = @($base | Select-Object -Skip 1)
        if (-not (Test-Path $Py)) { & $base[0] @baseRest -m venv .venv }
        Ok ".venv ready"
        Say "3/4 Packages (requirements-runner.txt)"
        & $Py -m pip install --quiet --upgrade pip
        & $Py -m pip install --quiet -r requirements-runner.txt
        if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
        Ok "packages installed"
        Say "4/4 Secrets and services"
        Check-Secrets; Check-Services
        if ($script:failed) { Say "Setup finished with problems above."; exit 1 }
        Say "Ready. Next: scripts\windows_demo.ps1 console"
    }
    "check" { Check-Secrets; Check-Services; if ($script:failed) { exit 1 } }
    "console" {
        Need-Venv
        $acc = & $Py -c "import json; d=json.load(open('.frontends_credentials.json'))['desk_accounts']; [print(e, v['tenant'], v['role']) for e, v in d.items()]"
        Say "Desk accounts (email, tenant, role):"
        $i = 0; $list = @()
        foreach ($line in $acc) { $i++; $list += ($line -split " ")[0]; Write-Host "  $i. $line" }
        $pick = Read-Host "Account number to copy its password to the clipboard (Enter to skip)"
        if ($pick -match "^\d+$" -and [int]$pick -ge 1 -and [int]$pick -le $list.Count) {
            $email = $list[[int]$pick - 1]
            $pw = & $Py -c "import json,sys; print(json.load(open('.frontends_credentials.json'))['desk_accounts'][sys.argv[1]]['password'], end='')" $email
            Set-Clipboard -Value $pw; $pw = $null
            Ok "password for $email copied to the clipboard (not shown)"
        }
        Start-Process "$Api/console/"
        Say "Console opened. 'ops@' accounts are approvers, 'support@' accounts file and view disputes."
        Say "Widget demo pages: $Api/demo/tenant-a  (and tenant-b, tenant-c)"
    }
    "walkthrough" {
        Need-Venv
        if (-not $Arg1 -or -not $Arg2) { throw "Usage: walkthrough <dispute id, e.g. dsp_1234> <tenant-a|tenant-b|tenant-c>" }
        & $Py scripts\walkthrough.py --dispute $Arg1 --tenant $Arg2
    }
    "recorded" { Need-Venv; & $Py scripts\walkthrough.py runs\disputes\20261226T172354Z\D-C01 }
    "demos" { Need-Venv; & $Py scripts\failure_demos.py all }
    "demo" {
        Need-Venv
        if ($Arg1 -notin "cross-tenant", "injection", "over-limit") { throw "Usage: demo <cross-tenant|injection|over-limit>" }
        & $Py scripts\failure_demos.py $Arg1
    }
    # The engine, validator and walkthrough tests need only the demo packages; the rest need the server stacks.
    "tests" { Need-Venv; & $Py -m pytest -q tests\test_engine.py tests\test_validator.py tests\test_walkthrough.py }
    default { Get-Help $PSCommandPath -Detailed | Out-Host; Write-Host (Get-Content $PSCommandPath -TotalCount 20 | Out-String) }
}

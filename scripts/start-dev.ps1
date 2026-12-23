# BhoomiSetu AI — Start Local Backend & Frontend (Project-Owned PIDs Only)
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PidFile = Join-Path $RepoRoot "tmp\bhoomisetu-dev-pids.json"
$LogDir = Join-Path $RepoRoot "tmp"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$VenvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    throw "Missing .venv. Run .\scripts\setup.ps1 first."
}

# Only start the existing BhoomiSetu cluster on D:\BhoomiSetu. Never reinitialize or contact port 5432.
$BsHome = if ($env:BHOOMISETU_HOME) { $env:BHOOMISETU_HOME } else { "D:\BhoomiSetu" }
$PgCtl = Join-Path $BsHome "Runtime\PostgreSQL\pgsql\bin\pg_ctl.exe"
$DataDir = Join-Path $BsHome "Data\PostgreSQL"
if ((Test-Path -LiteralPath $PgCtl) -and (Test-Path -LiteralPath (Join-Path $DataDir "PG_VERSION"))) {
    & $PgCtl -D $DataDir status | Out-Null
    if ($LASTEXITCODE -eq 3 -and -not (Get-NetTCPConnection -State Listen -LocalPort 5433 -ErrorAction SilentlyContinue)) {
        $PgLog = Join-Path $BsHome "Logs\pg16.log"
        New-Item -ItemType Directory -Force -Path (Split-Path $PgLog) | Out-Null
        $PgStart = Start-Process -FilePath $PgCtl -ArgumentList @("-D", "`"$DataDir`"", "-l", "`"$PgLog`"", "-o", "`"-h 127.0.0.1 -p 5433`"", "start") -PassThru -WindowStyle Hidden
        if (-not $PgStart.WaitForExit(30000) -or $PgStart.ExitCode -ne 0) {
            Write-Warning "BhoomiSetu PostgreSQL startup pending or failed. Check the project database log."
        }
    }
}

foreach ($port in @(8000, 5173)) {
    $busy = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    if ($busy) {
        throw "Port $port is already occupied by PID $($busy[0].OwningProcess). Stop it or free the port before starting."
    }
}

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$env:PYTHONPATH = "$RepoRoot;$RepoRoot\apps\api"
$env:RESEARCH_MODE_ENABLED = "true"
$apiProc = Start-Process -FilePath $VenvPy `
    -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") `
    -WorkingDirectory $RepoRoot `
    -RedirectStandardOutput (Join-Path $LogDir "api-stdout.log") `
    -RedirectStandardError (Join-Path $LogDir "api-stderr.log") `
    -PassThru -WindowStyle Hidden

Write-Host "Starting Vite frontend on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
$webDir = Join-Path $RepoRoot "apps\web"
$webProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList @("run", "dev") `
    -WorkingDirectory $webDir `
    -RedirectStandardOutput (Join-Path $LogDir "web-stdout.log") `
    -RedirectStandardError (Join-Path $LogDir "web-stderr.log") `
    -PassThru -WindowStyle Hidden

@{ api_pid = $apiProc.Id; web_pid = $webProc.Id } | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

Start-Sleep -Seconds 3
Write-Host ""
Write-Host "BhoomiSetu AI is running locally (AWS_EXECUTION_ENABLED=false):" -ForegroundColor Green
Write-Host "  Frontend : http://127.0.0.1:5173"
Write-Host "  Backend  : http://127.0.0.1:8000"
Write-Host "  API Docs : http://127.0.0.1:8000/docs"
Write-Host "  Stop cmd : .\scripts\stop-dev.ps1"

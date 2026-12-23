# BhoomiSetu AI — Stop ONLY Project-Owned Local Dev Processes
$ErrorActionPreference = "Continue"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PidFile = Join-Path $RepoRoot "tmp\bhoomisetu-dev-pids.json"

if (-not (Test-Path $PidFile)) {
    Write-Host "No active BhoomiSetu PID record found ($PidFile)." -ForegroundColor Yellow
    exit 0
}

$pids = Get-Content $PidFile | ConvertFrom-Json
foreach ($entry in @(@{ name = "backend"; id = $pids.api_pid }, @{ name = "frontend"; id = $pids.web_pid })) {
    if ($entry.id) {
        $proc = Get-Process -Id $entry.id -ErrorAction SilentlyContinue
        if ($proc) {
            Stop-Process -Id $entry.id -Force -ErrorAction SilentlyContinue
            Write-Host "Stopped $($entry.name) (PID $($entry.id))." -ForegroundColor Green
        }
    }
}
# Also stop any child node/vite spawned directly by npm.cmd inside this project if listening on 5173/8000
foreach ($port in @(8000, 5173)) {
    $conns = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($c.OwningProcess)" -ErrorAction SilentlyContinue
        if ($p -and $p.CommandLine -and $p.CommandLine -like "*BhoomiSetu*") {
            Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
            Write-Host "Stopped project child process on port $port (PID $($p.ProcessId))." -ForegroundColor Green
        }
    }
}
Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "Shutdown complete." -ForegroundColor Cyan

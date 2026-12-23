# BhoomiSetu AI — One-Command Local Setup (No Global Installs, No System Policy Changes)
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

Write-Host "=== Setting up BhoomiSetu AI (Local-First, `$0 Cloud) ===" -ForegroundColor Cyan

# 1. Python Virtual Environment
$VenvDir = Join-Path $RepoRoot ".venv"
$VenvPy = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    Write-Host "Creating Python virtual environment (.venv)..." -ForegroundColor White
    python -m venv $VenvDir
} else {
    Write-Host "Reusing existing .venv." -ForegroundColor DarkGray
}

Write-Host "Installing backend dependencies..." -ForegroundColor White
& $VenvPy -m pip install -r (Join-Path $RepoRoot "apps\api\requirements.txt") -q

# 2. Frontend Dependencies
$WebDir = Join-Path $RepoRoot "apps\web"
if (-not (Test-Path (Join-Path $WebDir "node_modules"))) {
    Write-Host "Installing frontend dependencies..." -ForegroundColor White
    Push-Location $WebDir
    try { npm install } finally { Pop-Location }
} else {
    Write-Host "Reusing existing apps\web\node_modules." -ForegroundColor DarkGray
}

Write-Host "Setup complete. Run .\scripts\start-dev.ps1 to launch backend and frontend." -ForegroundColor Green

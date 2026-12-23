# BhoomiSetu AI — Local Environment Verification Script (Windows PowerShell)
$ErrorActionPreference = "Continue"

Write-Host "=== BhoomiSetu AI Environment Verification ===" -ForegroundColor Cyan

foreach ($cmd in @("python", "node", "npm", "git", "psql", "tesseract")) {
    $found = Get-Command $cmd -ErrorAction SilentlyContinue
    if ($found) {
        Write-Host "[OK]      $cmd -> $($found.Source)" -ForegroundColor Green
    } else {
        Write-Host "[MISSING] $cmd (not in PATH)" -ForegroundColor Yellow
    }
}

$venvPy = Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"
if (Test-Path $venvPy) {
    Write-Host "[OK]      .venv -> $venvPy" -ForegroundColor Green
} else {
    Write-Host "[MISSING] .venv (run scripts\setup.ps1)" -ForegroundColor Yellow
}

$nm = Join-Path $PSScriptRoot "..\apps\web\node_modules"
if (Test-Path $nm) {
    Write-Host "[OK]      apps\web\node_modules present" -ForegroundColor Green
} else {
    Write-Host "[MISSING] apps\web\node_modules (run scripts\setup.ps1)" -ForegroundColor Yellow
}

foreach ($port in @(8000, 5173, 5432, 5433)) {
    $busy = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    if ($busy) {
        Write-Host "[IN USE]  Port $port (PID $($busy[0].OwningProcess))" -ForegroundColor Magenta
    } else {
        Write-Host "[FREE]    Port $port" -ForegroundColor DarkGray
    }
}
$localPg = Join-Path $env:LOCALAPPDATA "BhoomiSetu\postgresql\pgsql\bin\postgres.exe"
if (Test-Path $localPg) {
    Write-Host "[OK]      Isolated PostgreSQL 16 -> $localPg" -ForegroundColor Green
} else {
    Write-Host "[MISSING] Isolated PostgreSQL 16 (see docs\DATABASE_SETUP.md)" -ForegroundColor Yellow
}

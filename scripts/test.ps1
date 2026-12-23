# BhoomiSetu AI — Run All Phase 1A Automated Checks
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$VenvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"

Write-Host "=== Backend pytest ===" -ForegroundColor Cyan
& $VenvPy -m pytest

Write-Host "=== Backend ruff ===" -ForegroundColor Cyan
& $VenvPy -m ruff check core adapters apps/api tests

Push-Location (Join-Path $RepoRoot "apps\web")
try {
    Write-Host "=== Frontend typecheck ===" -ForegroundColor Cyan
    npm run typecheck
    Write-Host "=== Frontend vitest ===" -ForegroundColor Cyan
    npm run test
    Write-Host "=== Frontend production build ===" -ForegroundColor Cyan
    npm run build
} finally {
    Pop-Location
}

Write-Host "All Phase 1A checks passed." -ForegroundColor Green

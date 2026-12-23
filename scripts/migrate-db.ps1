# BhoomiSetu AI — Run Alembic Migrations (Non-Destructive Upgrade Only)
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$VenvAlembic = Join-Path $RepoRoot ".venv\Scripts\alembic.exe"

Push-Location $RepoRoot
try {
    & $VenvAlembic upgrade head
    & $VenvAlembic current
} finally {
    Pop-Location
}

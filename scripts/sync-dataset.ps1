# BhoomiSetu AI — Idempotent Dataset Metadata Sync into PostgreSQL
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$VenvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
& $VenvPy (Join-Path $RepoRoot "scripts\sync_dataset_metadata.py")

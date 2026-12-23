param([switch]$Repair)
$ErrorActionPreference="Stop"
Push-Location (Join-Path $PSScriptRoot "..")
try {
    $Options = @()
    if ($Repair) { $Options += "--repair" }
    & .\.venv\Scripts\python.exe -m scripts.evidence reconcile @Options
    if ($LASTEXITCODE -ne 0) { throw "Evidence operation failed." }
} finally { Pop-Location }

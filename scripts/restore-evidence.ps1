param([Parameter(Mandatory=$true)][string]$BackupId)
$ErrorActionPreference="Stop"
Push-Location (Join-Path $PSScriptRoot "..")
try {
    $Options = @()
    if ($Repair) { $Options += "--repair" }
    & .\.venv\Scripts\python.exe -m scripts.evidence restore --backup $BackupId
    if ($LASTEXITCODE -ne 0) { throw "Evidence operation failed." }
} finally { Pop-Location }

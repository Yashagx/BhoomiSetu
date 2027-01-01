# Build a sanitized release archive excluding secrets, virtualenvs, node_modules, models, and raw datasets.
param([string]$OutPath = "D:\BhoomiSetu\Temp\bhoomisetu-release.zip")
$ErrorActionPreference = "Stop"
$src = "D:\BhoomiSetu\Project"
$stage = Join-Path ([System.IO.Path]::GetTempPath()) ("bs_rel_" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $stage, (Split-Path $OutPath) | Out-Null
try {
    $include = @("apps", "agents", "core", "adapters", "knowledge", "eval", "pipelines", "rules", "migrations", "alembic.ini", "pyproject.toml", "deploy")
    foreach ($item in $include) {
        $p = Join-Path $src $item
        if (Test-Path $p) { Copy-Item -Recurse -Force $p (Join-Path $stage $item) }
    }
    Get-ChildItem -Recurse -Path $stage -Include ".env", "*.pem", "*.key", "node_modules", "__pycache__", "*.pyc" -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    if (Test-Path $OutPath) { Remove-Item -Force $OutPath }
    Compress-Archive -Path "$stage\*" -DestinationPath $OutPath -CompressionLevel Optimal
    Write-Host "Sanitized release created: $OutPath" -ForegroundColor Green
} finally {
    Remove-Item -Recurse -Force $stage -ErrorAction SilentlyContinue
}

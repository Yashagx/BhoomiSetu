# BhoomiSetu AI — Start Portable Local llama.cpp Server (127.0.0.1:8081, CPU-only, low memory)
param(
    [int]$Port = 8081,
    [int]$CtxSize = 1024,
    [int]$Threads = 4,
    [string]$ModelPath = ""
)
$ErrorActionPreference = "Stop"
$BsHome = if ($env:BHOOMISETU_HOME) { $env:BHOOMISETU_HOME } else { "D:\BhoomiSetu" }
$ServerExe = Join-Path $BsHome "Runtime\llama.cpp\llama-server.exe"
$LogFile = Join-Path $BsHome "Logs\llama-server.log"
$PidFile = Join-Path $BsHome "Temp\llama-server.pid"

if (-not (Test-Path -LiteralPath $ServerExe)) {
    throw "llama-server.exe not found at $ServerExe"
}
if (-not $ModelPath) {
    $found = Get-ChildItem -Path (Join-Path $BsHome "Models\Qwen3") -Filter "*.gguf" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $found) { throw "No .gguf model found under $BsHome\Models\Qwen3" }
    $ModelPath = $found.FullName
}

$existing = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
if ($existing) {
    Write-Host "Local LLM server already listening on 127.0.0.1:$Port (PID $($existing[0].OwningProcess))." -ForegroundColor Yellow
    exit 0
}

New-Item -ItemType Directory -Force -Path (Split-Path $LogFile), (Split-Path $PidFile) | Out-Null
$proc = Start-Process -FilePath $ServerExe `
    -ArgumentList @("-m", "`"$ModelPath`"", "--host", "127.0.0.1", "--port", "$Port", "-c", "$CtxSize", "-t", "$Threads", "--parallel", "1") `
    -RedirectStandardOutput $LogFile `
    -RedirectStandardError "$LogFile.err" `
    -WindowStyle Hidden `
    -PassThru
Set-Content -Path $PidFile -Value $proc.Id -Encoding ASCII
Write-Host "Started llama-server.exe (PID $($proc.Id)) on http://127.0.0.1:$Port with $ModelPath (ctx=$CtxSize, threads=$Threads)." -ForegroundColor Green

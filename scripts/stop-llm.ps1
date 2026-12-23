# BhoomiSetu AI — Stop Only BhoomiSetu-Owned Local llama.cpp Server
param([int]$Port = 8081)
$BsHome = if ($env:BHOOMISETU_HOME) { $env:BHOOMISETU_HOME } else { "D:\BhoomiSetu" }
$PidFile = Join-Path $BsHome "Temp\llama-server.pid"

if (Test-Path -LiteralPath $PidFile) {
    $pidVal = [int](Get-Content -LiteralPath $PidFile -Raw).Trim()
    $p = Get-Process -Id $pidVal -ErrorAction SilentlyContinue
    if ($p -and $p.ProcessName -match "llama") {
        Stop-Process -Id $pidVal -Force
        Write-Host "Stopped BhoomiSetu llama-server (PID $pidVal)." -ForegroundColor Green
    }
    Remove-Item -Force -LiteralPath $PidFile -ErrorAction SilentlyContinue
} else {
    $conns = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
        if ($p -and $p.ProcessName -match "llama") {
            Stop-Process -Id $c.OwningProcess -Force
            Write-Host "Stopped BhoomiSetu llama-server on port $Port (PID $($c.OwningProcess))." -ForegroundColor Green
        }
    }
}

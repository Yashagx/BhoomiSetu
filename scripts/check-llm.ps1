# BhoomiSetu AI — Check Local llama.cpp Server Health
param([int]$Port = 8081)
try {
    $resp = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 3
    Write-Host "llama.cpp server HEALTHY on http://127.0.0.1:$Port" -ForegroundColor Green
    $resp | ConvertTo-Json -Depth 3
} catch {
    Write-Host "llama.cpp server UNAVAILABLE on http://127.0.0.1:$Port ($($_.Exception.Message))" -ForegroundColor Yellow
}

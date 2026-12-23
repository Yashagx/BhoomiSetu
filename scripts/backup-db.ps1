# BhoomiSetu AI — Safe Local PostgreSQL Backup (Excludes Credentials from Filename; Gitignored)
$ErrorActionPreference = "Stop"
$BsHome = if ($env:BHOOMISETU_HOME) { $env:BHOOMISETU_HOME } else { "D:\BhoomiSetu" }
$PgBin = Join-Path $BsHome "Runtime\PostgreSQL\pgsql\bin"
$BackupDir = Join-Path $BsHome "Backups"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$Stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$OutFile = Join-Path $BackupDir "bhoomisetu_dev_$Stamp.dump"

$SecretDir = Join-Path $BsHome "Runtime\Secrets"
$OwnerUrl = (Get-Content (Join-Path $SecretDir "pg_owner_url.txt") -Raw).Trim()
# Convert SQLAlchemy URL to standard libpq URI without printing it
$PgUri = $OwnerUrl -replace "^postgresql\+psycopg://", "postgresql://"

& (Join-Path $PgBin "pg_dump.exe") --format=custom --no-owner --no-acl -f $OutFile $PgUri
Write-Host "Backup saved: $OutFile ($([math]::Round((Get-Item $OutFile).Length/1KB,1)) KB)" -ForegroundColor Green

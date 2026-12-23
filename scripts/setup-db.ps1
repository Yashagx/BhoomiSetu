# BhoomiSetu AI — Provision Isolated Local PostgreSQL 16 Cluster (Outside OneDrive)
# Never modifies system PostgreSQL services, MySQL, or unrelated projects (e.g., Banarsi Gathri).
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$BsHome = if ($env:BHOOMISETU_HOME) { $env:BHOOMISETU_HOME } else { "D:\BhoomiSetu" }
$PgBase = Join-Path $BsHome "Runtime\PostgreSQL"
$PgBin = Join-Path $PgBase "pgsql\bin"
$PgData = Join-Path $BsHome "Data\PostgreSQL"
$PgLog = Join-Path $BsHome "Logs\pg16.log"
$Port = 5433

if (-not (Test-Path (Join-Path $PgBin "initdb.exe"))) {
    throw "PostgreSQL 16 binaries not found at $PgBin. Download official EnterpriseDB PostgreSQL 16 zip first."
}

$SecretDir = Join-Path $BsHome "Runtime\Secrets"
New-Item -ItemType Directory -Force -Path $SecretDir | Out-Null

function New-StrongLocalPassword {
    $bytes = New-Object byte[] 24
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    return ([Convert]::ToBase64String($bytes) -replace "[+/=]", "x")
}

$EnvLocalPath = Join-Path $RepoRoot ".env"

if (-not (Test-Path (Join-Path $PgData "PG_VERSION"))) {
    Write-Host "Initializing isolated PostgreSQL 16 cluster at $PgData (port $Port, 127.0.0.1 only)..." -ForegroundColor Cyan
    $pwAdmin = New-StrongLocalPassword
    $pwOwner = New-StrongLocalPassword
    $pwApp = New-StrongLocalPassword
    $pwTest = New-StrongLocalPassword

    $pwFile = Join-Path $SecretDir "pg_init.tmp"
    Set-Content -Path $pwFile -Value $pwAdmin -NoNewline -Encoding ASCII
    try {
        & (Join-Path $PgBin "initdb.exe") -D $PgData -U postgres --auth=scram-sha-256 --encoding=UTF8 --locale=C --pwfile=$pwFile | Out-Null
    } finally {
        Remove-Item $pwFile -Force -ErrorAction SilentlyContinue
    }

    # Harden postgresql.conf to bind strictly to localhost on dedicated port 5433
    Add-Content -Path (Join-Path $PgData "postgresql.conf") -Value "`nlisten_addresses = '127.0.0.1'`nport = $Port`npassword_encryption = scram-sha-256`n"

    # Start cluster WITHOUT piping pg_ctl stdout (prevents PowerShell 5.1 pipe hang)
    Start-Process -FilePath (Join-Path $PgBin "pg_ctl.exe") -ArgumentList @("-D", "`"$PgData`"", "-l", "`"$PgLog`"", "start") -WindowStyle Hidden
    Start-Sleep -Seconds 3

    # Create isolated roles & databases (never superuser for runtime!)
    $env:PGPASSWORD = $pwAdmin
    $sql = @"
CREATE ROLE bhoomisetu_owner LOGIN PASSWORD '$pwOwner' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE ROLE bhoomisetu_app LOGIN PASSWORD '$pwApp' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE ROLE bhoomisetu_test LOGIN PASSWORD '$pwTest' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE bhoomisetu_dev OWNER bhoomisetu_owner;
CREATE DATABASE bhoomisetu_test OWNER bhoomisetu_owner;
"@
    $sql | & (Join-Path $PgBin "psql.exe") -h 127.0.0.1 -p $Port -U postgres -d postgres -v ON_ERROR_STOP=1 | Out-Null

    # Least-privilege grants on dev & test DBs
    foreach ($db in @("bhoomisetu_dev", "bhoomisetu_test")) {
        $grantSql = @"
REVOKE ALL ON DATABASE $db FROM PUBLIC;
GRANT CONNECT ON DATABASE $db TO bhoomisetu_owner, bhoomisetu_app, bhoomisetu_test;
GRANT ALL ON SCHEMA public TO bhoomisetu_owner;
GRANT USAGE ON SCHEMA public TO bhoomisetu_app, bhoomisetu_test;
ALTER DEFAULT PRIVILEGES FOR ROLE bhoomisetu_owner IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO bhoomisetu_app;
ALTER DEFAULT PRIVILEGES FOR ROLE bhoomisetu_owner IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO bhoomisetu_app;
ALTER DEFAULT PRIVILEGES FOR ROLE bhoomisetu_owner IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON TABLES TO bhoomisetu_test;
ALTER DEFAULT PRIVILEGES FOR ROLE bhoomisetu_owner IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO bhoomisetu_test;
"@
        $grantSql | & (Join-Path $PgBin "psql.exe") -h 127.0.0.1 -p $Port -U postgres -d $db -v ON_ERROR_STOP=1 | Out-Null
    }
    Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue

    # Persist ignored .env securely (never printed to stdout or committed to Git!)
    $envContent = @"
# Local BhoomiSetu AI Environment (GITIGNORED — NEVER COMMIT)
APP_NAME=BhoomiSetu AI
APP_VERSION=0.1.0
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=8000
APP_LOG_LEVEL=INFO
FRONTEND_ORIGIN=http://127.0.0.1:5173

AWS_EXECUTION_ENABLED=false
AWS_REGION=ap-south-1
AWS_PROJECT_BUDGET_USD=120
AWS_PROTECTED_RESERVE_USD=80
AWS_OUT_OF_POCKET_ALLOWED=false
AWS_PAID_PLAN_ALLOWED=false
AWS_EXTERNAL_PAYMENT_ALLOWED=false
AWS_AUTOMATIC_PURCHASES_ALLOWED=false

LLM_PROVIDER=mock
OCR_PROVIDER=mock
STORAGE_PROVIDER=local
LOCAL_STORAGE_PATH=./local_storage
RESEARCH_MODE_ENABLED=true

DATABASE_URL=postgresql+psycopg://bhoomisetu_app:$pwApp@127.0.0.1:$Port/bhoomisetu_dev
DATABASE_MIGRATION_URL=postgresql+psycopg://bhoomisetu_owner:$pwOwner@127.0.0.1:$Port/bhoomisetu_dev
DATABASE_TEST_URL=postgresql+psycopg://bhoomisetu_owner:$pwOwner@127.0.0.1:$Port/bhoomisetu_test
DATABASE_TEST_RUNTIME_URL=postgresql+psycopg://bhoomisetu_test:$pwTest@127.0.0.1:$Port/bhoomisetu_test
"@
    Set-Content -Path $EnvLocalPath -Value $envContent -Encoding UTF8
    # Keep only the local admin hash/reference outside repo for disposable backup/restore checks
    Set-Content -Path (Join-Path $SecretDir "pg_owner_url.txt") -Value "postgresql+psycopg://bhoomisetu_owner:$pwOwner@127.0.0.1:$Port/bhoomisetu_dev" -NoNewline -Encoding UTF8
    Set-Content -Path (Join-Path $SecretDir "pg_admin_pw.txt") -Value $pwAdmin -NoNewline -Encoding UTF8
    Write-Host "PostgreSQL 16 cluster initialized, roles restricted, and .env written (gitignored; passwords NOT displayed)." -ForegroundColor Green
} else {
    & (Join-Path $PgBin "pg_ctl.exe") -D $PgData status 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) {
    Start-Process -FilePath (Join-Path $PgBin "pg_ctl.exe") -ArgumentList @("-D", "`"$PgData`"", "-l", "`"$PgLog`"", "start") -WindowStyle Hidden
    Start-Sleep -Seconds 3
    }
    Write-Host "Existing BhoomiSetu PostgreSQL 16 cluster is running on 127.0.0.1:$Port." -ForegroundColor Green
}

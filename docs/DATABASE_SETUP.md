# Local PostgreSQL 16 Setup & Recovery (`docs/DATABASE_SETUP.md`)

- **Installation Method:** Official EnterpriseDB PostgreSQL `16.11-1` portable Windows x64 binaries (zero admin UAC, zero system service changes, zero impact on `MySQL80` or unrelated projects).
- **Location (Outside OneDrive):**
  - Binaries: `%LOCALAPPDATA%\BhoomiSetu\postgresql\pgsql\bin\`
  - Data Cluster: `%LOCALAPPDATA%\BhoomiSetu\pgdata16\`
  - Backups: `%LOCALAPPDATA%\BhoomiSetu\backups\` (never in Git, zero credentials in filename)
  - Local Secrets: `.env` (gitignored) & `%LOCALAPPDATA%\BhoomiSetu\secrets\`
- **Network & Auth:** Bound strictly to **`127.0.0.1:5433`** with **`scram-sha-256`**. Public access disabled.
- **Databases & Roles:**
  - `bhoomisetu_dev` (owner: `bhoomisetu_owner`; runtime DML: `bhoomisetu_app`)
  - `bhoomisetu_test` (isolated test DB; role: `bhoomisetu_test`)
- **Operations:**
  - Initialize / start cluster: `.\scripts\setup-db.ps1`
  - Migrate: `.\scripts\migrate-db.ps1`
  - Sync dataset metadata: `.\scripts\sync-dataset.ps1`
  - Backup (custom dump): `.\scripts\backup-db.ps1`
  - Recovery sequence if dev DB unavailable: (1) check `pg_ctl status`, (2) restart cluster via `.\scripts\setup-db.ps1`, (3) verify backup by restoring into a **separate disposable DB** (`pg_restore`), never overwriting active dev DB blindly, (4) re-run `.\scripts\sync-dataset.ps1` for idempotent research metadata restore.

## Phase 2A update · 23 December 2026

The current single head `36a0bb7501d3` follows `f2b5a89ff442`. Both existing public schemas were already current. The three additions are `case_number_sequences` (annual counter), `case_notes` and `case_parcel_references` (both scoped by investigation). Case metadata now includes sandbox provenance, idempotency and archive fields. Audit events link to cases. Versions enforce case-scoped content uniqueness. There are 26 application tables plus Alembic metadata. See [Phase 2A](handbooks/PHASE_2A_HANDBOOK.md).

Do not replay the historical migration over populated Phase 1C tables without a separate migration plan. Required columns and changed status constraints assume an empty operational baseline. Back up the private evidence directory alongside PostgreSQL.

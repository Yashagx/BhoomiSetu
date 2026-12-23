# Database Migrations Guide (`docs/architecture/DATABASE_MIGRATIONS.md`)

- **Tool:** Alembic `1.14.1` configured via `alembic.ini` and `migrations/env.py` targeting `core.db.base.Base.metadata`.
- **Authoritative Schema Policy:** Never call `Base.metadata.create_all()` during application startup. All schema changes ship as version-controlled Alembic revisions.
- **Role Separation:** Run migrations as **`bhoomisetu_owner`** (`DATABASE_MIGRATION_URL`). Runtime FastAPI connects as **`bhoomisetu_app`** (DML only — no DDL, no superuser).
- **Commands (PowerShell):**
  - Upgrade: `.\scripts\migrate-db.ps1` (runs `alembic upgrade head && alembic current`)
  - Check drift: `.\.venv\Scripts\alembic.exe check`
  - **Safe Rollback Rule:** Never run destructive `alembic downgrade` against `bhoomisetu_dev` if it contains data. Test downgrade/re-upgrade strictly against a disposable database (e.g., `bhoomisetu_test` or `bhoomisetu_disposable`).

## Phase 2A update · 23 December 2026

The Phase 2A head `36a0bb7501d3` follows `f2b5a89ff442`. Both existing public schemas were already current. The three additions are `case_number_sequences` (annual counter), `case_notes` and `case_parcel_references` (both scoped by investigation). Case metadata now includes sandbox provenance, idempotency and archive fields. Audit events link to cases. Versions enforce case-scoped content uniqueness. There are 26 application tables plus Alembic metadata. See [Phase 2A](../handbooks/PHASE_2A_HANDBOOK.md).

Do not replay the historical migration over populated Phase 1C tables without a separate migration plan. Required columns and changed status constraints assume an empty operational baseline. Back up the private evidence directory alongside PostgreSQL.

## Phase 2B · 23 December 2026

Single head `48ac695e0a1e` follows `36a0bb7501d3`. There are 28 application tables plus Alembic. Both existing databases are current. Run `alembic current`, `alembic heads` and `alembic check` to inspect. Do not replay applied history. Verify a coordinated evidence backup before any future change. [Technical handbook](../handbooks/PHASE_2B_HANDBOOK.md).

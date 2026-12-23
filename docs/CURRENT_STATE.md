# Current Project State (`docs/CURRENT_STATE.md`)

**23 December 2026 · Phase 2B VERIFIED**
Stop here. Phase 2C is NOT STARTED. See [session recovery](SESSION_RECOVERY.md).

## Completed Phases
- **Phase 0A (`VERIFIED`):** Blueprint, 25/25 SHA-256 manifest, Console Home/IAM snapshot, policies, handbooks.
- **Phase 0B (`DEFERRED` account console / `VERIFIED` docs):** Official AWS docs baselines verified (`$0.00`).
- **Phase 1A (`VERIFIED`):** Git (`main`), `.venv`, `core/`, `adapters/providers/`, FastAPI (`5` endpoints), React UI (`Dashboard`, `System Status`, `Settings`, `11` `Planned` routes), `5` PowerShell scripts, tests & browser verified.
- **Phase 1B (`VERIFIED`):** Canonical manifest `v1.0.0` (preserving `v0.1.0`), case registry, 5 exported JSON Schemas, 25 cached WEBP thumbnails, 25 annotation scaffolds (`0 HUMAN_VERIFIED`), 9 candidate discrepancies (`D01`–`D15`), 5 isolated case GT scaffolds, Decimal area + Indic/date normalization, case-level splits (`NOT_BLIND_PREVIOUSLY_INSPECTED`), public dataset APIs (`8` endpoints) + isolated research APIs (`4` endpoints, `403` when off), React **Dataset Explorer**, **Annotation Review**, and **Dataset Integrity** pages, **`22/22 pytest`, `0 ruff`, `0 tsc`, `8/8 Vitest`, `vite build PASS`, 4-viewport live browser PASS, `25/25` pre & post SHA-256**.
- **Phase 1C (`VERIFIED`):** Isolated local **PostgreSQL `16.11`** (`127.0.0.1:5433`, `scram-sha-256`, outside OneDrive at `%LOCALAPPDATA%\BhoomiSetu\pgdata16`), `bhoomisetu_dev` & `bhoomisetu_test`, restricted DML-only runtime role `bhoomisetu_app`, **23 canonical SQLAlchemy 2.x ORM models** (`24` public tables incl. `alembic_version`), Alembic migration `f2b5a89ff442` (`alembic check` clean, disposable rollback verified), idempotent dataset sync (`1` version, `5` cases, `25` docs, `0` operational rows, `0` real AWS rows), `FinancialLedgerService` (`SELECT ... FOR UPDATE`, 8-thread concurrency PASS), `83.1 KB` backup + disposable `pg_restore` PASS, `4` new live DB/budget/sync endpoints, React **Database & Persistence Status** + **Financial Safeguards** UI, **`29/29 pytest`, `0 ruff`, `0 tsc`, `8/8 Vitest`, `vite build PASS`, 4-viewport + degraded-mode + recovery browser PASS, `25/25` SHA-256**.

- **Phase 2A (`VERIFIED`)** · PostgreSQL-backed investigations and numbered drafts, parcels, notes, activity, checklist, versioned local documents, research replay and React workflow. The Phase 2A revision `36a0bb7501d3` had 27 tables including Alembic. 50 pytest and 13 Vitest passed. Ruff, type checking, build, browser workflow and four widths passed. The dev baseline remains 0 investigations and 0 uploads. See [handover](handovers/PHASE_2A_HANDOVER.md).

- **Phase 2B (`VERIFIED`)** · Multi-file intake, isolated retries, library, local image and PDF inspection, version-specific human observations and recoverable evidence storage. One head `48ac695e0a1e`, 29 public tables, 25 approved records and zero operational investigations. 57 pytest and 19 Vitest passed. Four browser sizes plus targeted latency checks. [Handover](handovers/PHASE_2B_HANDOVER.md) · [Technical handbook](handbooks/PHASE_2B_HANDBOOK.pdf).

## Live Running Servers (Localhost Only)
- PostgreSQL 16.11: `127.0.0.1:5433` (`bhoomisetu_dev` / `bhoomisetu_test`)
- Frontend: `http://127.0.0.1:5173` (`/system/status`, `/research/dataset`, `/research/annotations`, `/research/integrity`)
- Backend: `http://127.0.0.1:8000` (Swagger: `/docs`, `RESEARCH_MODE_ENABLED=true` local dev)

## Financial & Cloud Status
- Application-recorded expenditure **`$0.00 / $120.00`** (`$80.00` protected reserve untouched, `$0.00` out-of-pocket, `AWS_EXECUTION_ENABLED=false`).

# BhoomiSetu AI — Phase 1C Technical & Academic Handbook

**Document Version:** `v1.0`  
**Phase Identifier:** `Phase 1C — PostgreSQL Database Architecture, Persistence, Migrations & Financial Ledger`  
**Completion Date:** `23 December 2026`  
**Project Owner:** Yash Agarwal (`ya1675@srmist.edu.in`), SRM Institute of Science and Technology, Kattankulathur Campus  
**Cloud Expenditure:** **`$0.00`** (Zero RDS/cloud DBs; isolated local PostgreSQL `16.11`)

---

## 1. Phase Overview & PostgreSQL Provisioning
Phase 1C establishes the **persistent relational database foundation** using an isolated, project-local **PostgreSQL `16.11`** instance (official EnterpriseDB portable Windows x64 binaries, `309.1 MB`, SHA-256 `3761aee1252a2083679020b5dc79c75df2d567eea708a2cbb9f6ff5402e27101`) stored outside OneDrive at `%LOCALAPPDATA%\BhoomiSetu\pgdata16`.
- **Network & Auth:** Bound strictly to `127.0.0.1:5433` with `scram-sha-256` (zero public exposure, zero `trust` auth, zero impact on `MySQL80` or unrelated projects such as Banarsi Gathri).
- **Databases:** `bhoomisetu_dev` (development) and `bhoomisetu_test` (isolated test DB).
- **Restricted Roles:** `bhoomisetu_owner` (migrations/DDL), `bhoomisetu_app` (runtime DML only — no superuser, no DDL, no role creation), `bhoomisetu_test` (test DB role).
- **Secrets Hygiene:** Random 24-byte local passwords stored strictly inside gitignored `.env` and `%LOCALAPPDATA%\BhoomiSetu\secrets\`; zero credentials appear in code, docs, chat, logs, or screenshots.

## 2. Core Database Concepts Explained (Student-Friendly)
1. **Why PostgreSQL?** Reliable open-source ACID relational database with strong constraints, composite foreign keys, row-level locking (`SELECT ... FOR UPDATE`), exact `NUMERIC` precision, and selective `JSONB` support.
2. **ORM (SQLAlchemy 2.x):** Maps Python classes cleanly to PostgreSQL tables so developers write typed, parameterized queries instead of fragile raw SQL strings.
3. **Alembic Migrations:** Version-controlled schema scripts (`f2b5a89ff442`) tracking exact database evolution — we **never** call `create_all()` at app startup.
4. **Primary & Foreign Keys:** `UUID` PKs avoid sequential guessing; `ON DELETE RESTRICT` protects historical evidence from accidental cascade deletes; **composite FKs** `(id, investigation_case_id)` guarantee entities, claims, findings, and evidence cannot leak across investigations.
5. **Normalization & Selective JSONB:** Core queryable fields (IDs, states, survey numbers, costs, checksums, dates) use typed columns; flexible provider metadata uses `JSONB`.
6. **Transactions & ACID:** Every write executes atomically inside `session_scope()` — either every step commits together or rolls back completely on error.
7. **Connection Pooling & Health Probes:** `pool_pre_ping=True`, `pool_size=5`, `connect_timeout=5s`; `probe_database()` reports `connected` / `disconnected` / `not_configured` / `migration_pending` / `degraded` without leaking DSNs.
8. **Claims vs. Facts:** Conflicting ownership claims coexist independently in `claims` linked to supporting or contradictory `evidence_references`.
9. **Research vs. Operational Separation:** `dataset_versions`/`dataset_cases`/`dataset_documents` stay strictly distinct from `investigation_cases`/`findings` (`0` operational rows seeded!).
10. **Financial Usage Ledger:** Exact `NUMERIC(14, 6)` + Python `Decimal` + `SELECT ... FOR UPDATE` serializes concurrent reservations against the `$110` suspension threshold and `$120` hard cap (`$80` reserve untouched; `$0` out-of-pocket).

## 3. All 23 Canonical Tables & Verification Results
- **Modules:** A (`dataset_versions`, `dataset_cases`, `dataset_documents`), B (`investigation_cases`), C (`documents`, `document_versions`, `document_pages`), D (`entities`, `entity_aliases`, `land_parcels`, `entity_relationships`), E (`claims`, `evidence_references`, `claim_evidence_links`), F (`events`, `findings`, `finding_evidence_links`, `verification_results`), G (`processing_jobs`, `agent_executions`), H (`aws_usage_ledger`, `financial_budget_state`), I (`audit_events`).
- **Alembic Migration `f2b5a89ff442` (`phase1c_initial_relational_schema`):**
  - `bhoomisetu_dev`: **`24` public tables** (`23` canonical + `alembic_version`), `alembic check` -> **`No new upgrade operations detected.`**
  - `bhoomisetu_test`: **`24` public tables**, **upgrade → downgrade base → upgrade head VERIFIED**.
- **Idempotent Metadata Sync (`scripts/sync_dataset_metadata.py`):**
  - Run 1: `inserted: {versions: 1, cases: 5, documents: 25}` (`25/25` SHA-256 verified pre & post)
  - Run 2: `inserted: {versions: 0, cases: 0, documents: 0}`, `unchanged: {versions: 1, cases: 5, documents: 25}`
  - Operational tables: **`0` cases, `0` findings, `0` real AWS ledger transactions**.
- **Backup & Disposable Restore:** `pg_dump --format=custom` (`83.1 KB`) restored cleanly into disposable `bhoomisetu_restore_check`: **`5` cases, `25` docs, `0` operational cases, `0` ledger rows** (disposable DB dropped immediately).
- **Automated Tests:** **`29 / 29 pytest PASSED`** (incl. 7 real PostgreSQL `16.11` integration, composite-FK, 20 financial policy checks, and 8-thread concurrent reservation stress test: **`3 RESERVED`, `5 REJECTED`, `$90.00 <= $110.00`**), **`0` ruff errors**, **`0` tsc errors**, **`8 / 8 Vitest PASSED`**, **`vite build PASS` (`242.15 kB` JS)**.

## 4. Operations & Recovery (PowerShell)
- Initialize / start cluster: `.\scripts\setup-db.ps1`
- Migrate schema: `.\scripts\migrate-db.ps1`
- Sync dataset metadata: `.\scripts\sync-dataset.ps1`
- Backup dev DB: `.\scripts\backup-db.ps1`
- Run full app & tests: `.\scripts\start-dev.ps1` · `.\scripts\test.ps1`

## 5. Troubleshooting Encountered in Phase 1C
1. **`Expand-Archive` slow on 1000s of small files:** Cancelled cleanly and switched to Windows built-in `tar.exe` (~54s for 309.1 MB).
2. **`pg_ctl start | Out-Null` pipe hang in PowerShell 5.1:** Detached `postgres.exe` inherited the pipe handle; fixed `setup-db.ps1` to launch `pg_ctl` via `Start-Process` (zero piping) and rotated the empty cluster's admin password cleanly via `postgres.exe --single` (no re-initdb, no `trust` auth!).
3. **Missing `migrations\versions\` directory:** Created folder before `alembic revision --autogenerate`, producing clean revision `f2b5a89ff442`.
4. **`DROP DATABASE` inside multi-statement `psql -c`:** Separated into individual `-c` calls so PostgreSQL runs `DROP`/`CREATE DATABASE` outside a transaction block.

## 6. Viva & Technical Interview Q&A (20 Questions)
1. **Why store PostgreSQL data outside OneDrive?** Cloud-sync locks and partial file syncing corrupt live WAL/data pages in PostgreSQL clusters.
2. **Why `scram-sha-256` on `127.0.0.1:5433` instead of `trust`?** Enforces strong salted password authentication locally and avoids clashing with default port `5432`.
3. **Why separate `bhoomisetu_owner` and `bhoomisetu_app`?** Runtime web code never needs DDL/superuser rights; compromise of an API route cannot drop tables or create roles.
4. **Why avoid `Base.metadata.create_all()` in FastAPI startup?** `create_all()` cannot safely evolve existing tables or track version history; Alembic provides reproducible, auditable migrations.
5. **What does `alembic check` prove?** That SQLAlchemy metadata matches the live PostgreSQL schema with zero unmigrated drift.
6. **How do composite foreign keys prevent cross-case evidence contamination?** Foreign keys on `(claim_id, investigation_case_id)` enforce at the DB engine level that both records belong to the same case.
7. **Why `ON DELETE RESTRICT` on evidence and document tables?** Prevents accidental cascading deletion of primary legal/audit provenance.
8. **Why store `survey_number` as `VARCHAR` instead of `INTEGER`?** Indian survey IDs contain slashes, letters, dashes, and meaningful leading zeroes (`57/2AA`, `042/1B`).
9. **Why keep conflicting claims in separate rows?** Legal/public-record investigation requires surfacing disagreement, never silently overwriting an earlier owner name.
10. **Why `NUMERIC(14, 6)` + `Decimal` for the financial ledger?** Binary floating-point accumulates rounding drift (e.g., `0.1 + 0.2 != 0.3`), unacceptable for cost accounting.
11. **How does `SELECT ... FOR UPDATE` prevent budget race conditions?** Acquires an exclusive row lock on `financial_budget_state`, forcing parallel callers to evaluate remaining budget sequentially — proven with 8 threads (`3 RESERVED`, `5 REJECTED`).
12. **Why hold reservations on `UNKNOWN_OUTCOME`?** If a network timeout happens after AWS receives a request, releasing the reservation could allow double-spending past `$110`.
13. **Why exclude `simulated` rows from `real_aws_ledger_actual_usd`?** Keeps test simulations strictly separated from genuine cloud billing figures.
14. **Do application-level reservations guarantee an account-wide hard limit?** No — they cannot block manual Console actions or delayed AWS billing; reconcile regularly with AWS Billing Console.
15. **Why separate `dataset_cases` from `investigation_cases`?** Keeps approved research benchmarks cleanly isolated from future real operational investigations (`0` fake ops cases).
16. **Why no PNG binaries inside PostgreSQL?** Storing multi-MB images bloats backups and RAM; referencing immutable files via SHA-256 + portable path keeps DB backups fast (`83.1 KB`).
17. **What proves dataset sync is idempotent?** Running `sync_dataset_metadata.py` twice inserted `1/5/25` on Run 1 and `0/0/0` (`1/5/25 unchanged`) on Run 2.
18. **Why test `downgrade base` only on `bhoomisetu_test`?** Destructive rollbacks must never risk real data in `bhoomisetu_dev`.
19. **How was the backup verified?** Custom-format `pg_dump` was restored via `pg_restore` into disposable `bhoomisetu_restore_check`, confirming exact `5/25/0/0` row counts before dropping the temp DB.
20. **What is the difference between `automated_critic` and `human_reviewer` in `verification_results`?** Enforces truthful attribution so AI critiques never masquerade as independent human legal sign-off.

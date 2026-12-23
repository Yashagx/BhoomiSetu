# BhoomiSetu AI — Database Architecture (`docs/architecture/DATABASE_ARCHITECTURE.md`)

**Status:** `IMPLEMENTED` (Phase 1C — PostgreSQL 16, SQLAlchemy 2.x sync + `psycopg` v3, Alembic)  
**Isolation:** Project-local PostgreSQL 16 cluster outside OneDrive (`%LOCALAPPDATA%\BhoomiSetu\pgdata16`, `127.0.0.1:5433`, `scram-sha-256`). Zero system services modified; zero AWS RDS/cloud databases used (`$0.00` spend).

## 1. Design Principles
- **Normalized Relational Core + Selective JSONB:** Queryable attributes (`case_id`, `state`, `survey_number`, `checksum_sha256`, costs, dates) use strict typed columns (`UUID`, `NUMERIC`, `TIMESTAMPTZ`, `DATE`, `VARCHAR`); flexible provider metadata uses `JSONB`.
- **No Binaries in PostgreSQL:** Original PNGs live untouched in `BS/DATASET/`; database stores portable relative paths, sizes, dimensions, and SHA-256 checksums.
- **Claims ≠ Facts:** Conflicting ownership or extent claims persist independently linked to supporting, contradictory, or contextual `evidence_references`.
- **Research ≠ Operational:** `dataset_versions`/`dataset_cases`/`dataset_documents` stay strictly separate from `investigation_cases`/`documents`/`findings`. The 5 research cases are **never** inserted as operational investigations, and ground-truth labels remain isolated in `datasets/ground_truth/` + research-mode APIs.
- **Cross-Case Integrity:** Composite unique constraints (`(id, investigation_case_id)`) + composite foreign keys guarantee entities, relationships, claims, findings, and evidence cannot leak across investigations.
- **Restrictive Deletion (`ON DELETE RESTRICT`):** Historical evidence cannot vanish via accidental cascading deletes.
- **Restricted Runtime Privileges:** `bhoomisetu_owner` owns schema/migrations; `bhoomisetu_app` holds DML-only (`SELECT/INSERT/UPDATE/DELETE`, no superuser, no DDL); `bhoomisetu_test` operates strictly on `bhoomisetu_test`.
- **Synchronous SQLAlchemy 2.x Strategy:** Sync engine (`pool_pre_ping=True`, `pool_size=5`, `connect_timeout=5s`) used cleanly inside FastAPI `def` routes (threadpool-executed — zero event-loop blocking, zero mixed sync/async transactions).

## 2. Functional Modules (23 Canonical Tables)
| Module | Tables | Purpose |
| :--- | :--- | :--- |
| **A. Dataset Mgmt** | `dataset_versions`, `dataset_cases`, `dataset_documents` | Versioned manifest & checksum metadata (`1` ver, `5` cases, `25` docs) |
| **B. Operational Cases** | `investigation_cases` | Future real investigations (`0` seeded) |
| **C. Documents** | `documents`, `document_versions`, `document_pages` | Immutable version history & page-level metadata |
| **D. Entities & Parcels** | `entities`, `entity_aliases`, `land_parcels`, `entity_relationships` | Canonical people/orgs/parcels, string survey IDs, relational edges |
| **E. Claims & Provenance** | `claims`, `evidence_references`, `claim_evidence_links` | Conflicting claims + supporting/contradictory evidence |
| **F. Events & Findings** | `events`, `findings`, `finding_evidence_links`, `verification_results` | Timelines, discrepancies, critic vs human reviewer separation |
| **G. BRAHMA Execution** | `processing_jobs`, `agent_executions` | Job tracking, idempotency, retries, timing |
| **H. Financial Ledger** | `aws_usage_ledger`, `financial_budget_state` | Exact `NUMERIC` cost ledger, `SELECT ... FOR UPDATE` reservations (`$120`/`$80`/`$110`/`$0`) |
| **I. Auditability** | `audit_events` | Append-oriented sanitized audit trail |

## Phase 2A update · 23 December 2026

The Phase 2A head `36a0bb7501d3` follows `f2b5a89ff442`. Both existing public schemas were already current. The three additions are `case_number_sequences` (annual counter), `case_notes` and `case_parcel_references` (both scoped by investigation). Case metadata now includes sandbox provenance, idempotency and archive fields. Audit events link to cases. Versions enforce case-scoped content uniqueness. There are 26 application tables plus Alembic metadata. See [Phase 2A](../handbooks/PHASE_2A_HANDBOOK.md).

Do not replay the historical migration over populated Phase 1C tables without a separate migration plan. Required columns and changed status constraints assume an empty operational baseline. Back up the private evidence directory alongside PostgreSQL.

## Phase 2B · 23 December 2026

Single head `48ac695e0a1e` follows `36a0bb7501d3`. There are 28 application tables plus Alembic. Each batch item owns a separate transaction. The case lock protects active capacity and per-case duplicate detection. Immutable objects plus an exported PostgreSQL snapshot form the backup boundary. [Technical handbook](../handbooks/PHASE_2B_HANDBOOK.md).

# Changelog (`docs/CHANGELOG.md`)

## Phase 2B · 23 December 2026 · VERIFIED

Added `48ac695e0a1e`, upload queue and retry, library and review tools, exact-version observations, explicit integrity checks, storage reconciliation, coordinated backup and a typed eligibility contract. Fixed blank date filtering, independent pytest discovery, stale preview event handling and public-schema restore selection. Preserved the original 2A APIs and all approved evidence. [Handover](handovers/PHASE_2B_HANDOVER.md).

All notable project governance, architecture, dataset, and implementation changes are recorded here.

## [0.4.0-phase1c-complete] — 2026-12-23
### Added
- Isolated local **PostgreSQL `16.11`** (`127.0.0.1:5433`, `scram-sha-256`, `%LOCALAPPDATA%\BhoomiSetu\pgdata16`), `bhoomisetu_dev` & `bhoomisetu_test`, and restricted roles (`bhoomisetu_owner`, `bhoomisetu_app`, `bhoomisetu_test`).
- **23 canonical SQLAlchemy 2.x ORM models** (`core/db/models/{dataset,investigation,claims,ledger}.py`), `core/db/{base,session,repositories,financial_ledger}.py`, Alembic migration `f2b5a89ff442`, and `scripts/{setup-db,migrate-db,sync-dataset,backup-db}.ps1` + `scripts/sync_dataset_metadata.py`.
- `FinancialLedgerService` with `NUMERIC(14, 6)` + `Decimal` + `SELECT ... FOR UPDATE` concurrency protection (`$30/$60/$90/$105/$110/$120` thresholds, `$80` reserve).
- Live DB/budget/sync FastAPI endpoints (`apps/api/app/api/v1/database.py`) and React **Database & Persistence Status** + **Financial Safeguards** UI (`apps/web/src/pages/SystemStatusPage.tsx`).
- Architecture docs (`docs/architecture/*.md`, `docs/DATABASE_SETUP.md`), `docs/handbooks/PHASE_1C_HANDBOOK.md`/`.pdf`, `docs/review/PHASE_1C_DATABASE_RESEARCH_EVIDENCE.pdf`, and `docs/handovers/PHASE_1C_HANDOVER.md`.

### Verified
- `alembic check` clean (`f2b5a89ff442`), `29/29 pytest` (incl. 7 real PG 16 tests + 20 financial scenarios + 8-thread concurrency test), `0` ruff errors (`apps/api core adapters pipelines tests`), `0` tsc errors, `8/8 Vitest`, `vite build PASS` (`242.15 kB` JS), `25/25` SHA-256 exact match, and live 4-viewport + degraded-mode + recovery browser PASS.

## [0.3.0-phase1b-complete] — 2026-12-22
### Added
- Canonical manifest `v1.0.0` (preserving `v0.1.0`), `case_registry_v1.0.0.json`, 5 JSON Schemas, 25 cached WEBP thumbnails, 25 document annotation scaffolds (`REQUIRES_REVIEW`), 9 candidate discrepancies (`D01`–`D15`), 5 isolated case ground-truth scaffolds, evaluation splits (`holdout_3_2`, `LOCO`, `LOSO`), and metric placeholders (`eval/reports/`).
- `core/contracts/{dataset,annotations,evidence}/models.py`, `pipelines/dataset/{discovery,integrity,normalization,thumbnails}.py`, `eval/{datasets/splits,metrics/schemas}.py`, `scripts/build_dataset_artifacts.py`.
- 8 public dataset endpoints (`/api/v1/datasets/*`) + 4 research-mode-isolated endpoints (`/api/v1/research/*`, `403` when off).
- React Research Workspace pages: `DatasetExplorerPage`, `AnnotationReviewPage`, `DatasetIntegrityPage` + Vitest suite.
- `docs/handbooks/PHASE_1B_HANDBOOK.md`/`.pdf`, `docs/review/PHASE_1B_DATASET_RESEARCH_EVIDENCE.pdf`, and `docs/handovers/PHASE_1B_HANDOVER.md`.

### Verified
- Pre & Post `25/25` SHA-256 original PNG matches; `22/22 pytest`; `0 ruff errors`; `0 tsc errors`; `8/8 Vitest`; `vite build PASS`; 4-viewport live browser PASS (`0` overflow, `0` console/HTTP errors).

## [0.2.0-phase1a-complete] — 2026-12-19
### Added
- **Phase 0B:** `docs/handbooks/PHASE_0B_HANDBOOK.md`/`.pdf` and `docs/handovers/PHASE_0B_HANDOVER.md` (account-level checks cleanly `DEFERRED`; official AWS docs verified; `$0.00` spend).
- **Phase 1A:** Local Git init (`main`), `.venv`, `pyproject.toml`, `apps/api/requirements.txt`, `core/` (`settings`, `providers`, `router`, `logging`), `adapters/providers/{llm,ocr,storage}`, FastAPI backend (`apps/api/app/` with 5 endpoints + `/docs`), React+TS+Vite+Tailwind frontend (`apps/web/` with BrandMark SVG, AppLayout, Dashboard, System Status, read-only Settings, 11 honest `Planned` routes), `5` PowerShell scripts (`scripts/*.ps1`), unit/API/Vitest suites, `7` live sanitized UI screenshots, `docs/handbooks/PHASE_1A_HANDBOOK.md`/`.pdf`, and `docs/handovers/PHASE_1A_HANDOVER.md`.

### Verified
- `11/11 pytest`, `0 ruff errors`, `0 tsc errors`, `5/5 Vitest`, `vite build PASS`, `git check-ignore PASS`, and live 4-viewport (`1440x900`, `1366x768`, `768x1024`, `390x844`) + offline/recovery browser verification (`0` console errors, `0` horizontal overflow).

## [0.1.0-phase0a-complete] — 2026-12-19
### Added
- Created [docs/governance/AUTONOMOUS_DEVELOPMENT_POLICY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/governance/AUTONOMOUS_DEVELOPMENT_POLICY.md), [docs/aws/AWS_FINANCIAL_POLICY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/aws/AWS_FINANCIAL_POLICY.md), and [docs/aws/AWS_COST_CONTROL_ARCHITECTURE.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/aws/AWS_COST_CONTROL_ARCHITECTURE.md).
- Created 8 AWS discovery & planning reports under `docs/aws/` (`AWS_ACCOUNT_DISCOVERY.md`, `AWS_CREDIT_VERIFICATION.md`, `AWS_EXISTING_RESOURCE_INVENTORY.md`, `AWS_SERVICE_AVAILABILITY.md`, `BEDROCK_MODEL_COMPARISON.md`, `OCR_LANGUAGE_COMPATIBILITY.md`, `AWS_FINANCIAL_STRATEGY.md`, `AWS_SECURITY_RECOMMENDATIONS.md`).
- Generated `docs/handbooks/PHASE_0A_HANDBOOK.md`, validated `docs/handbooks/PHASE_0A_HANDBOOK.pdf`, and `docs/handovers/PHASE_0A_HANDOVER.md`.

### Changed
- Superseded preliminary USD 80 planning budget with permanent **USD 120.00 cumulative ceiling / USD 80.00 protected reserve / USD 0.00 out-of-pocket** policy and updated `.env.example`, `AGENTS.md`, `AWS_COST_TRACKER.md`, `DECISION_LOG.md`, and governance registers.
- Recorded optional MFA deferral (`SEC-001`) and deferred `BhoomiSetu-Observer` creation to Phase 0C (unfinished IAM draft cancelled cleanly).

### Verified
- Re-verified `25/25` SHA-256 checksums in `dataset_manifest.json`.
- Verified Console Home (`AWS Free Plan`, `$200.00`, `18 June 2027`, `ap-south-1`) and IAM Dashboard (`0` users, `0` groups, `3` roles, `0` root access keys, `0` MFA devices).
- Verified official AWS documentation for Free Plan, Amazon Bedrock (`ap-south-1`), and Amazon Textract language support.

## [0.0.1-phase0a-checkpoint] — 2026-12-18 (Superseded by 0.1.0)
### Added
- Generated [datasets/manifests/dataset_manifest.json](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/datasets/manifests/dataset_manifest.json) for all 25 approved synthetic PNG records with SHA-256 checksums, dimensions, file sizes, languages, and observed discrepancy notes.
- Created baseline `.gitignore` and `.env.example` (no secrets; AWS execution opt-in disabled by default).
- Created permanent governance and planning documentation: `AGENTS.md`, `README.md`, and `docs/` registers (`PROJECT_CONTEXT.md`, `MASTER_ROADMAP.md`, `REQUIREMENTS_TRACEABILITY.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_STATUS.md`, `DECISION_LOG.md`, `AWS_RESOURCE_REGISTER.md`, `AWS_COST_TRACKER.md`, `DATASET_REGISTER.md`, `RESEARCH_EVALUATION.md`, `TEST_REPORT.md`, `KNOWN_ISSUES.md`, `CURRENT_STATE.md`, `NEXT_STEPS.md`, `MASTER_HANDBOOK.md`, `PHASE_HANDOVER.md`).

### Verified
- Inspected all 10 pages of `BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf`, `BS/` PDFs, and `Major Project.zip` historical artifacts.
- Verified 25/25 SHA-256 byte-for-byte match between `BS/DATASET/` and `Major Project.zip` backup; visually inspected all 25 PNG documents.

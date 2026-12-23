# BhoomiSetu AI

**An LLM-Powered, Multi-Agent, Domain-Specialized Legal and Public-Record Intelligence Framework**

BhoomiSetu AI processes heterogeneous collections of scanned land and public records, extracts structured facts with field-level provenance, resolves entities across documents, constructs an explainable knowledge graph, detects cross-document discrepancies, and produces evidence-grounded investigation reports for authorized human review.

> **Current phase** · Phase 2B VERIFIED on 23 December 2026. Phase 2C is NOT STARTED.
> **AWS Policy:** AWS Free Plan (`$200.00` displayed, expires `18 June 2027`) · **`$120.00` cumulative project cap · `$80.00` protected reserve · `$0.00` out-of-pocket** (`AWS_EXECUTION_ENABLED=false` default)  
> **Primary Source of Truth:** [BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf)  
> **Academic Milestone:** SRM Institute of Science and Technology — Review 1 (9 January 2027, Target TRL 2–3)

---

## Verified Existing Assets
- **Technical Blueprint:** [BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf)
- **Dataset Documentation:** [BS/BhoomiSetu_Synthetic_Dataset_Approach.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/BS/BhoomiSetu_Synthetic_Dataset_Approach.pdf) and [BS/BhoomiSetu_Phase_1_Dataset_Review_Report.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/BS/BhoomiSetu_Phase_1_Dataset_Review_Report.pdf)
- **Approved Starter Dataset:** 25 guide-approved synthetic PNG land-record images across 5 Indian states (`BS/DATASET/`), catalogued with SHA-256 checksums in [datasets/manifests/dataset_manifest.json](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/datasets/manifests/dataset_manifest.json)
- **Historical Review 0 Archive:** [Major Project.zip](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/Major%20Project.zip) (Review 0 slides, backlog, release plan, guide oversight register, SRM Review 1 rubrics)

## Implemented & Verified Foundations (Phases 0A–2B)
- **Local Application Foundation (Phase 1A):** FastAPI backend (`127.0.0.1:8000`), React + TypeScript + Vite + Tailwind frontend (`127.0.0.1:5173`), provider interfaces (`MockLLM`, `MockOCR`, `LocalStorage`), and PowerShell dev scripts (`scripts/*.ps1`).
- **Dataset Engineering & Research Workspace (Phase 1B):** Canonical manifest `v1.0.0` (preserving `v0.1.0`), 25 approved synthetic PNGs (`25/25` SHA-256 verified), 5 fictional cases, 25 cached WEBP thumbnails, 25 annotation scaffolds (`0 HUMAN_VERIFIED`), 9 candidate discrepancies, and Dataset Explorer / Annotation Review / Integrity UIs.
- **PostgreSQL Persistence & Financial Ledger (Phase 1C):** Isolated local PostgreSQL `16.11` (`127.0.0.1:5433`, `scram-sha-256`, outside OneDrive), `bhoomisetu_dev` & `bhoomisetu_test`, DML-only `bhoomisetu_app` role, **23 canonical SQLAlchemy 2.x ORM models** (`24` tables incl. `alembic_version`), Alembic migration `f2b5a89ff442`, idempotent dataset sync (`1/5/25`), `FinancialLedgerService` (`SELECT ... FOR UPDATE`), live DB/budget/sync APIs, and System Status UI.

- **Phase 2A** adds PostgreSQL investigations, versioned local uploads, document preparation checks and approved research replay. The Phase 2A revision `36a0bb7501d3` had 27 public tables including Alembic. See the [handbook](docs/handbooks/PHASE_2A_HANDBOOK.pdf), [faculty evidence](docs/review/PHASE_2A_INVESTIGATION_RESEARCH_EVIDENCE.pdf) and [session recovery](docs/SESSION_RECOVERY.md).
- **Phase 2B** adds multi-file upload, recoverable batches, the [local library](http://127.0.0.1:5173/documents), version comparison, manual evidence regions, integrity checks and coordinated backups. PostgreSQL head `48ac695e0a1e` has 29 public tables including Alembic. See [technical handbook](docs/handbooks/PHASE_2B_HANDBOOK.pdf), [faculty evidence](docs/review/PHASE_2B_DOCUMENT_INTELLIGENCE_EVIDENCE.pdf) and [handover](docs/handovers/PHASE_2B_HANDOVER.md).

## Planned (Not Yet Implemented)
- Private S3 adapter (Phase 2C, requires separate authorization)
- OCR, Amazon Bedrock adapter, BRAHMA LangGraph orchestration, Entity/Graph/Discrepancy/Critic agents (Phases 3A–5C)
- Research benchmarks & evaluation suite (Phase 6A)

---

## Governance & Documentation Index
- [AGENTS.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/AGENTS.md) — Permanent rules for development agents
- [docs/PROJECT_CONTEXT.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/PROJECT_CONTEXT.md) — Full background & domain context
- [docs/CURRENT_STATE.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/CURRENT_STATE.md) — Live session state
- [docs/MASTER_ROADMAP.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/MASTER_ROADMAP.md) — Phased roadmap through June 2027
- [docs/ARCHITECTURE.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/ARCHITECTURE.md) — Software, multi-agent, data, and AWS architecture
- [docs/REQUIREMENTS_TRACEABILITY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/REQUIREMENTS_TRACEABILITY.md) — Functional & non-functional requirements matrix
- [docs/DATASET_REGISTER.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/DATASET_REGISTER.md) — Dataset inventory & observed anomalies
- [docs/AWS_RESOURCE_REGISTER.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/AWS_RESOURCE_REGISTER.md) & [docs/AWS_COST_TRACKER.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/AWS_COST_TRACKER.md) — Cloud inventory & USD 120 ceiling / USD 80 protected reserve policy
- [docs/governance/AUTONOMOUS_DEVELOPMENT_POLICY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/governance/AUTONOMOUS_DEVELOPMENT_POLICY.md) — Standing autonomous engineering policy
- [docs/handbooks/PHASE_1C_HANDBOOK.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/handbooks/PHASE_1C_HANDBOOK.md) & [PHASE_1C_HANDBOOK.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/handbooks/PHASE_1C_HANDBOOK.pdf) — Complete Phase 1C PostgreSQL & Financial Ledger handbook
- [docs/review/PHASE_1C_DATABASE_RESEARCH_EVIDENCE.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/review/PHASE_1C_DATABASE_RESEARCH_EVIDENCE.pdf) — Phase 1C Faculty Research Evidence PDF
- [docs/RESEARCH_EVALUATION.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/RESEARCH_EVALUATION.md) — Metrics, baselines, and evaluation methodology
- [docs/IMPLEMENTATION_STATUS.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/IMPLEMENTATION_STATUS.md) — Module-by-module implementation tracker
- [docs/PHASE_HANDOVER.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/PHASE_HANDOVER.md) — Latest phase handover

---

## Local Environment Baseline (Updated in Phase 1C)
- **OS:** Windows 11 (PowerShell 5.1)
- **Python:** 3.13.2 (isolated `.venv` with `fastapi`, `pydantic`, `sqlalchemy 2.0.59`, `alembic 1.14.1`, `psycopg[binary] 3.2.13`, `pytest`, `ruff`)
- **Database:** Isolated local PostgreSQL `16.11` (`127.0.0.1:5433`, `scram-sha-256`, `%LOCALAPPDATA%\BhoomiSetu\pgdata16`)
- **Node.js / npm:** v22.20.0 / 9.9.4
- **Git:** 2.46.0.windows.1 (local `main` branch initialized; no remote/push)
- **AWS CLI:** 1.44.78
- **Missing local tools (for Phase 3A):** `tesseract` + `pytesseract` (plus Indic language packs `tam`, `kan`, `mar`, `tel`, `ben`).

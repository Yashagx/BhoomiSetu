# BhoomiSetu AI — Master Development Roadmap (`docs/MASTER_ROADMAP.md`)

**Academic Milestones:**
- **Review 1:** 9 January 2027 (Target Maturity: **TRL 2–3**, working upload-to-report PoC)
- **Final Research Prototype:** June 2027 (Target: **v1.0 research prototype**)

---

## Stage A — Review 1 (18 December 2026 – 9 January 2027, TRL 2–3)

| Phase | Title | Scope & Core Deliverables | Status |
| :--- | :--- | :--- | :--- |
| **0A** | Project Discovery, Governance, Architecture, Dataset Inventory & AWS Read-Only Onboarding | Blueprint analysis, workspace & 25-file dataset inspection + SHA-256 manifest, RTM, architecture, governance & financial/autonomous policies, Console Home & IAM snapshot, `docs/aws/*.md`, Phase 0A handbook (`.md`/`.pdf`) & handover | `VERIFIED` (Complete; deep AWS inventory deferred to 0B) |
| **0B** | AWS Account Verification, Credits, Existing Resource Inventory & Service Check | Official AWS docs verified (`Nova`/`Titan`, Textract limits, S3 Free Tier); account-level console checks cleanly deferred pending restricted IAM session (`$0.00` spend) | `DEFERRED` (Console) / `VERIFIED` (Docs) |
| **0C** | AWS IAM, Least-Privilege Access, Budgets & Dev Auth | Configure `BhoomiSetu-Observer` / `Developer` / `Runtime` roles, AWS Budgets alerts (`$30/$60/$90/$105/$110`), local scoped AWS profile | `NOT STARTED` |
| **1A** | Repository Foundation & Dev Environment | Local Git (`main`), `.venv`, `core/`, `adapters/providers/`, FastAPI (`5` endpoints), React/TS/Vite/Tailwind UI, `5` PowerShell scripts, `pytest`/`ruff`/`Vitest`/`vite build`, live 4-viewport verification + handbooks | `VERIFIED` (Complete) |
| **1B** | Dataset Management, Annotation Structure & Ground Truth | Manifest `v1.0.0`, case registry, 25 scaffolds (`0 HUMAN_VERIFIED`), `D01`–`D15` taxonomy (`9` candidates), normalization, splits, integrity engine, 12 dataset/research APIs, Explorer/Review/Integrity UI, handbooks & faculty PDF | `VERIFIED` (Infra Complete; human labels pending) |
| **1C** | Database Design, Migrations & Canonical Schemas | Isolated PostgreSQL `16.11` (`127.0.0.1:5433`), `23` canonical ORM models (`24` tables), Alembic `f2b5a89ff442`, idempotent dataset sync (`1/5/25`), `FinancialLedgerService` (`SELECT ... FOR UPDATE`), live DB/budget APIs, System Status UI, handbooks & faculty PDF | `VERIFIED` (Complete) |
| **2A** | Investigation management | Local case and versioned document APIs, dashboard, investigator workflow, readiness and isolated replay. Processing jobs remain deferred. | `VERIFIED` |
| **2B** | Advanced document management | Batch recovery, library, version comparison, human citations, integrity and tested coordinated restore | `VERIFIED` |
| **2C** | Private Amazon S3 Storage Integration | Replaceable storage adapter with private encrypted S3 bucket + local fallback | `NOT STARTED` |
| **3A** | Multilingual OCR Pipeline & Preprocessing | OpenCV/Pillow preprocessing, OCR provider interface, local Tesseract/PaddleOCR benchmarking on Indic+English images, selective Textract adapter | `NOT STARTED` |
| **3B** | Amazon Bedrock Model Adapter & Mock Provider | Provider-independent LLM router, Bedrock adapter with token/cost caps, deterministic mock provider | `NOT STARTED` |
| **3C** | Document Intelligence Agent & Structured Extraction | Schema-validated JSON extraction with field-level page/bbox provenance and extraction uncertainty | `NOT STARTED` |
| **4A** | Entity Intelligence Agent & Entity Resolution | Person/parcel/org normalization, alias handling, candidate matching, duplicate/ambiguous tracking | `NOT STARTED` |
| **4B** | Knowledge Graph Construction & Visualization | NetworkX graph store + Cytoscape.js interactive graph explorer UI | `NOT STARTED` |
| **4C** | Cross-Document Discrepancy Detection | Deterministic numeric/area/identifier/ownership checks + LLM-assisted semantic explanation | `NOT STARTED` |
| **4D** | Deterministic Temporal Reasoning | Date normalization, event ordering, transition gap & mutation-lag detection, timeline API/UI | `NOT STARTED` |
| **5A** | BRAHMA Orchestration using LangGraph | Bounded state machine, conditional agent routing, retry/budget caps, disagreement recording | `NOT STARTED` |
| **5B** | Verification & Critic Agent | Evidence verification, unsupported-claim rejection, confidence decomposition, human-review flags | `NOT STARTED` |
| **5C** | Evidence-Grounded Investigation Reports | Structured case investigation brief + UI export + explicit limitations & reviewer actions | `NOT STARTED` |
| **6A** | Research Evaluation & Benchmarking | Extraction/Entity/Anomaly/Critic metrics, ground-truth evaluation table, baseline comparison | `NOT STARTED` |
| **6B** | Integration Testing & System Stabilization | End-to-end tests (`pytest` + Playwright), security/prompt-injection checks, cost audit | `NOT STARTED` |
| **6C** | Review 1 Demonstration & Academic Preparation | 5-document live demo script, TRL 2–3 evidence package, SRM Review 1 slides & validation prep | `NOT STARTED` |

---

## Stage B — Advanced Research (Jan–Feb 2027, v0.2)
- Improved Indic multilingual OCR & layout understanding
- Advanced entity resolution (phonetic/transliteration & cross-script matching)
- Graph-enhanced multi-hop reasoning & expanded temporal checks
- Expanded synthetic dataset toward Phase 2 target (25–125 connected records) & precision/recall benchmarks

## Stage C — Extended Intelligence (Mar–Apr 2027, v0.3)
- Stable versioned REST APIs (`/v1/*`) & strict domain adapter contract
- Small **Infrastructure Tender** domain adapter demonstration (proving domain independence)
- **News Intelligence Agent** (PIB, e-Gazette, state portals, GDELT) with source classification & URL provenance
- **Geospatial Intelligence Agent** (GeoPandas/Shapely, OSM/Bhuvan/Mappls, CRS-aware proximity/intersection)
- **Legal Reasoning Agent** (versioned, source-cited jurisdictional rules)
- Formal baseline comparisons (Generic LLM vs. Single LLM vs. Rules vs. RAG vs. Graph+RAG+Critic)

## Stage D — Final Research Prototype (May–Jun 2027, v1.0)
- Advanced model routing & cost/latency optimization
- Optional SLM fine-tuning/PEFT experiment (only if labelled data and compute justify; versioned & benchmarked before naming)
- Security hardening (malware scanning, signed API auth, tenant isolation)
- Python/JS SDK prototype, controlled temporary AWS demo deployment (with cleanup), final evaluation & paper preparation

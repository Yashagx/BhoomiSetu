# Requirements Traceability Matrix (`docs/REQUIREMENTS_TRACEABILITY.md`)

**Legend:**
- **Asset Classification:** `VERIFIED EXISTING` | `PROPOSED` | `ASSUMED` | `MISSING` | `DEFERRED`
- **Implementation Status:** `NOT STARTED` | `IN PROGRESS` | `IMPLEMENTED` | `VERIFIED` | `DEFERRED`

---

## 1. Functional Requirements (FR)

| Req ID | Feature / Capability | Module (Planned) | API Endpoint (Planned) | Dataset Dependency | AWS Dependency | Test Target (Planned) | Milestone / Phase | Asset Class | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **FR-01** | Case creation, jurisdiction, lifecycle and history | `apps/api`, `core/db`, `apps/web` | `POST /api/v1/cases` | Investigator input | None | `tests/integration/test_phase2a.py` | Review 1 / 2A | `VERIFIED EXISTING` | `VERIFIED` |
| **FR-02** | Validated uploads, versions and SHA-256 | `core/db/document_service.py`, storage adapter | `POST /api/v1/cases/{id}/documents` | Local PNG, JPEG and PDF fixtures | None, S3 deferred | `tests/integration/test_phase2a.py` | Review 1 / 2A | `VERIFIED EXISTING` | `VERIFIED` |
| **FR-20** | Bounded batch intake and recovery | UploadQueue and evidence API | `/api/v1/cases/{id}/batches` | Temporary fixtures | None | test_phase2b.py, Evidence.test.tsx | 2B | `VERIFIED EXISTING` | `VERIFIED` |
| **FR-21** | Library, version review, archive and integrity | DocumentLibrary and EvidencePane | `/api/v1/documents`, case versions | Synthetic cases | None | browser_phase2b.py, browser_preview.py | 2B | `VERIFIED EXISTING` | `VERIFIED` |
| **FR-22** | Two exact citations for human review | EvidenceViewer and evidence API | Case observations and comparison | Synthetic page and region | None | test_comparison, Evidence.test.tsx | 2B | `VERIFIED EXISTING` | `VERIFIED` |
| **FR-23** | Journal recovery and coordinated restore | evidence_storage and scripts/evidence | PowerShell scripts | Disposable data | None | test_interrupted, test_backup_restore | 2B | `VERIFIED EXISTING` | `VERIFIED` |
| **FR-24** | Source-only input eligibility | OCRInput | Version eligibility | Synthetic files | None | test_integrity_and_contract | 2B | `VERIFIED EXISTING` | `VERIFIED` |
| **FR-03** | Private encrypted cloud document storage behind adapter | `adapters/providers/storage` | `POST /v1/documents` | Approved synthetic PNGs | Amazon S3 (`ap-south-1` TBD) | `tests/integration/test_storage_adapter.py` | Review 1 / 2C | `PROPOSED` | `NOT STARTED` |
| **FR-04** | Multilingual image preprocessing & OCR abstraction | `pipelines/preprocessing`, `pipelines/ocr`, `adapters/providers/ocr` | Internal pipeline | 25 PNGs (`ta/kn/mr/te/bn/en`) | Optional Amazon Textract | `tests/unit/test_ocr_pipeline.py` | Review 1 / 3A | `PROPOSED` | `NOT STARTED` |
| **FR-05** | Provider-independent LLM router + Bedrock & Mock adapters | `core/model_router`, `adapters/providers/llm` | Internal router | Case prompts / schemas | Amazon Bedrock | `tests/unit/test_model_router.py` | Review 1 / 3B | `PROPOSED` | `NOT STARTED` |
| **FR-06** | Document Intelligence Agent: classify & extract schema-valid JSON with page/bbox provenance | `agents/document`, `pipelines/extraction` | `POST /v1/cases/{id}/analyze` | State-specific doc categories | Bedrock / Local OCR | `tests/integration/test_document_agent.py` | Review 1 / 3C | `PROPOSED` | `NOT STARTED` |
| **FR-07** | Entity Intelligence Agent: resolve people, parcels, orgs & track match uncertainty | `agents/entity`, `pipelines/normalization` | `GET /v1/cases/{id}/entities` | Cross-doc names/survey IDs | Bedrock (optional) | `tests/unit/test_entity_resolution.py` | Review 1 / 4A | `PROPOSED` | `NOT STARTED` |
| **FR-08** | Knowledge Graph construction & visualization | `knowledge/graph`, `apps/web` | `GET /v1/cases/{id}/graph` | Case entities & claims | None (NetworkX local) | `tests/integration/test_graph_api.py` | Review 1 / 4B | `PROPOSED` | `NOT STARTED` |
| **FR-09** | Cross-document deterministic & semantic discrepancy detection | `agents/reasoning`, `rules/common`, `rules/jurisdictional` | `GET /v1/cases/{id}/findings` | Planted discrepancies (area, mutation lag, refs) | Bedrock (explanations) | `tests/integration/test_discrepancy_detection.py` | Review 1 / 4C | `PROPOSED` | `NOT STARTED` |
| **FR-10** | Deterministic temporal ordering & transition gap checks | `agents/temporal` | `GET /v1/cases/{id}/timeline` | Sale deed vs mutation dates | None | `tests/unit/test_temporal_reasoning.py` | Review 1 / 4D | `PROPOSED` | `NOT STARTED` |
| **FR-11** | BRAHMA central orchestrator via bounded LangGraph state machine | `core/orchestrator`, `core/state` | `POST /v1/cases/{id}/analyze`, `GET /v1/jobs/{id}` | Multi-doc case | Bedrock (opt-in) | `tests/integration/test_brahma_flow.py` | Review 1 / 5A | `PROPOSED` | `NOT STARTED` |
| **FR-12** | Verification & Critic Agent: reject unsupported claims, record disagreements | `agents/critic` | `POST /v1/cases/{id}/verify` | Findings + raw evidence | Bedrock (optional) | `tests/unit/test_critic_agent.py` | Review 1 / 5B | `PROPOSED` | `NOT STARTED` |
| **FR-13** | Evidence-grounded investigation report & UI workflow | `apps/api`, `apps/web` | `GET /v1/cases/{id}/findings` | Complete 5-doc case | None | `tests/end_to_end/test_review1_flow.py` | Review 1 / 5C, 2B | `PROPOSED` | `NOT STARTED` |
| **FR-14** | Dataset manifest, SHA-256 integrity & isolated ground-truth evaluation | `datasets/manifests`, `eval/benchmarks`, `eval/metrics` | UI/CLI evaluation view | 25 approved PNGs + labels | None | `tests/integration/test_eval_harness.py` | Review 1 / 0A, 1B, 6A | `VERIFIED EXISTING` (manifest) / `PROPOSED` (eval) | `IN PROGRESS` |
| **FR-15** | Domain Adapter contract & secondary domain demo (Infrastructure Tender) | `adapters/domains/land_acquisition`, `adapters/domains/infrastructure_tender` | `POST /v1/cases` (`domain` param) | Tender synthetic fixture | Bedrock (opt-in) | `tests/integration/test_domain_adapters.py` | Stage C / v0.3 | `PROPOSED` | `NOT STARTED` |
| **FR-16** | News Intelligence Agent (official notices & secondary news with URL provenance) | `agents/news`, `sources/official`, `sources/news` | `POST /v1/cases/{id}/analyze` | Fictional/public notice queries | None | `tests/unit/test_news_agent.py` | Stage C / v0.3 (optional Review 1 preview) | `PROPOSED` | `NOT STARTED` |
| **FR-17** | Geospatial Intelligence Agent (CRS-aware proximity, intersection & map UI) | `agents/geospatial`, `knowledge/spatial`, `apps/web` | `GET /v1/cases/{id}/map` | Fictional parcel coords (e.g. KA P1–P4) | None | `tests/unit/test_geospatial_agent.py` | Stage C / v0.3 (optional Review 1 preview) | `PROPOSED` | `NOT STARTED` |
| **FR-18** | Legal Reasoning Agent with versioned, source-cited jurisdictional rules | `agents/legal`, `rules/jurisdictional` | `GET /v1/cases/{id}/findings` | State-specific rules | Bedrock (opt-in) | `tests/unit/test_legal_rules.py` | Stage C / v0.3 | `PROPOSED` | `NOT STARTED` |
| **FR-19** | Optional specialized SLM fine-tuning/PEFT & model routing benchmark | `core/model_router`, `eval/` | Internal router | Expanded labelled set (>125 docs) | SageMaker AI (if justified) | `eval/benchmarks/slm_vs_llm.py` | Stage D / v1.0 | `DEFERRED` | `NOT STARTED` |

---

## 2. Non-Functional Requirements (NFR)

| Req ID | Category | Requirement | Verification / Control Mechanism | Milestone | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **NFR-01** | **Explainability & Provenance** | Every extracted field and finding must reference `document_id`, page, field/span, raw vs. normalized value, method, and confidence decomposition (`extraction`, `entity_match`, `reasoning`). | Automated Critic check + unit test asserting failure when evidence ref is missing/invalid | Review 1 / 3C, 5B | `NOT STARTED` |
| **NFR-02** | **Human-in-the-Loop Safety** | System never declares legal title, fraud, criminal liability, compensation entitlement, or tender eligibility; always outputs caveats & human-review actions. | Output schema guardrails + Critic validation + UI disclaimers | Review 1 / 5B, 5C | `NOT STARTED` |
| **NFR-03** | **Prompt-Injection Defense** | Treat uploaded documents, OCR outputs, news text, and model outputs as untrusted data; block embedded instruction execution. | Strict JSON schema parsing, role separation, security tests with adversarial doc strings | Review 1 / 3C, 6B | `NOT STARTED` |
| **NFR-04** | **AWS Cost & Budget Safety** | Stay within verified AWS credits (`$120.00` cumulative ceiling, `$80.00` protected reserve, `$0.00` out-of-pocket); opt-in cloud calls (`AWS_EXECUTION_ENABLED=false` default). | `FinancialLedgerService` (`SELECT ... FOR UPDATE`, `$30/$60/$90/$105/$110` thresholds), AWS Budgets alerts, SHA-256 caching, mock providers | Phase 1C (`VERIFIED` local ledger) & Phase 0C | `VERIFIED` (local ledger) |
| **NFR-05** | **Least-Privilege Security** | Separate Observer, Developer, Runtime roles; zero secrets in code/Git/logs/frontend; temporary credentials preferred. | `.gitignore`, `.env.example`, IAM role design, repo secret scan | Phase 0C & ongoing | `IN PROGRESS` |
| **NFR-06** | **Dataset Integrity** | Never overwrite or alter the 25 approved PNG originals; separate ground truth from inference pipeline. | SHA-256 verification against `datasets/manifests/dataset_manifest.json` | Phase 0A, 1B | `IN PROGRESS` |
| **NFR-07** | **Domain & Provider Modularity** | Replaceable OCR, LLM, storage, and graph adapters; no single-state hardcoding in core orchestrator. | Abstract base classes / protocols + domain adapter registry | Review 1 / 1A, 3A, 3B | `NOT STARTED` |
| **NFR-08** | **UI Quality & Honesty** | Clean enterprise/government aesthetic (navy/forest green/teal/neutral), accessible contrast, no fake metrics or misleading mocks for unimplemented sections. | React + Tailwind component audit + Playwright UI verification | Review 1 / 2B, 6B | `PARTIALLY VERIFIED` (2B layouts passed, broader review deferred) |

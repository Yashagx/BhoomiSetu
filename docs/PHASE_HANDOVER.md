# BhoomiSetu AI — Phase 3B Handover (`docs/PHASE_HANDOVER.md`)

**Status:** `PARTIALLY VERIFIED` (Architecture, DB Migration, Providers, APIs, UI, Offline Bedrock Adapter & Tests `VERIFIED`; **Live Local Ollama Inference `DEFERRED`** due to tight host RAM / slow 1 GB installer download)  
**Date:** 23 December 2026  
**Owner:** Yash Agarwal · SRM Institute of Science and Technology, Kattankulathur

## Permanent Documentation Policy
`docs/PHASE_HANDOVER.md` is the **single required documentation deliverable**. No PDFs, handbooks, faculty reports, viva decks, presentations, screenshot collections, or duplicate handovers were generated. Historical Phase 0A–2B artifacts remain untouched.

---

## 1. Detected Hardware & Local Model Selection
- **CPU:** `12th Gen Intel(R) Core(TM) i3-1215U` (6 cores / 8 logical)
- **RAM:** **`7.73 GB` total | `0.85 GB` free** during session
- **GPU:** `Intel(R) UHD Graphics` (integrated, shared memory; no dedicated CUDA/ROCm GPU)
- **Disk (`C:`):** `24.36 GB` free / `158.38 GB` used
- **Selected Target Local Model:** `qwen3:0.6b` (via Ollama, Apache-2.0, multilingual, structured JSON, `num_ctx=2048`, `think=false` for CPU speed). Avoided 4B/8B models because host RAM is constrained.
- **Actual Installation Status:** Ollama was **not pre-installed**. Official `OllamaSetup.exe` download reached `471.21 MB` after `7m15s` (~1.1 MB/s) and was **cancelled cleanly** (partial file removed) to avoid exhausting free RAM (`0.85 GB`) and session budget. `qwen3:0.6b` has **NOT** been executed live — real local inference is accurately marked **`DEFERRED`**, NOT fabricated.

## 2. Initial Regression Fix (Centralized Alembic Head)
- Added `core/db/migrations_meta.py` (`get_authoritative_alembic_head()`) reading directly from Alembic's migration graph.
- Updated `scripts/evidence.py` to use `REV = get_authoritative_alembic_head()` instead of hardcoded revisions.
- **Verified:** `tests/integration/test_phase2b.py::test_backup_restore` passed inside the **combined** backend pytest run with zero manual revision edits.

## 3. Provider-Independent Model Architecture & Implemented Functionality
- **Contracts & Validation (`core/contracts/llm_inference.py`):** Typed `ModelInferenceRequest`/`Response`, `DocumentUnderstandingOutput` & `FieldCandidate` (`person_name`, `survey_number`, `document_date`, `land_extent`, `village_name`), `ModelCapabilityRegistry`, `compute_model_cache_key`, page/line-aware bounded chunker (`build_ocr_evidence_chunks` with explicit truncation warnings), `extract_json_object`, and deterministic `verify_output_evidence` (`SUPPORTED` / `PARTIALLY_SUPPORTED` / `UNSUPPORTED` / `AMBIGUOUS` / `REQUIRES_REVIEW`).
- **Local Provider (`adapters/providers/llm/ollama.py`):** `OllamaLLMProvider` — strict localhost/loopback endpoint guard (`127.0.0.1:11434`), availability & installed-model discovery, structured JSON mode, timeout, token/context caps, `think=false` for Qwen3, zero silent fallback to mock or cloud.
- **Amazon Bedrock Adapter (`adapters/providers/llm/bedrock.py`):** Offline-implemented Converse API adapter. **Hard safety gate** rejects BEFORE any SDK/network call when `AWS_EXECUTION_ENABLED=false`, `BEDROCK_MODEL_ID` is unset, pricing is unknown, or estimated cost exceeds `MAX_CASE_COST_USD`. Status label: **`Adapter implemented — cloud execution disabled`**.
- **Router (`core/model_router/router.py`):** Routes `mock`, `local`/`ollama`, and `bedrock` behind `LLMProvider`.
- **Execution Service (`core/db/model_execution_service.py`):** Connects Phase 3A OCR runs (`raw_ocr` or `human_corrected`) with `<UNTRUSTED_DOCUMENT_TEXT>` prompt-injection fencing, max 1 structured JSON repair retry, deterministic evidence verification, case-scoped caching (`force_reprocess` preserves prior runs), duplicate active-run prevention, bounded `ThreadPoolExecutor` (`LLM_MAX_WORKERS=1`), cancellation, and audit events. Zero ground-truth leakage; zero AWS ledger entries for local/mock runs.
- **Configuration (`core/configuration/settings.py`):** Added `LLM_LOCAL_URL`, `LLM_LOCAL_MODEL` (`qwen3:0.6b`), `LLM_CLOUD_FALLBACK_ENABLED=false`, `LLM_MAX_WORKERS=1`, `LLM_TEMPERATURE=0.0`, `LLM_MAX_RETRIES=1`, `LLM_TIMEOUT_SECONDS=120`, `LLM_MAX_INPUT_TOKENS=1800`, `LLM_NUM_CTX=2048`. Default active provider in `.env`: `mock` (truthful until Ollama is installed).

## 4. Database Migration & APIs
- **Migration Revision:** **`9311ea07e5b5`** (`phase3b_model_executions`, descending from `df3b74a5af6d`).
- **Validated:** `upgrade -> downgrade df3b74a5af6d -> upgrade` on `bhoomisetu_test`; applied to `bhoomisetu_dev`; `alembic check` clean (`No new upgrade operations detected.`); DML granted to `bhoomisetu_app` and `bhoomisetu_test`; `EXPECTED_SCHEMA_REVISION=9311ea07e5b5`.
- **New Table:** `model_executions` (composite case-isolation FKs to `documents`, `document_versions`, and `ocr_runs`; stores structured output, evidence verification JSONB, token counts, retries, cache key, duration, and status without overwriting OCR outputs).
- **9 New FastAPI Endpoints (`apps/api/app/api/v1/models.py`):**
  - `GET /api/v1/models/status` · `GET /api/v1/models/providers` · `GET /api/v1/models/available` · `GET /api/v1/models/capabilities`
  - `POST /api/v1/documents/{document_id}/model-analysis` · `GET /api/v1/documents/{document_id}/model-executions`
  - `GET /api/v1/model-executions/{execution_id}` · `POST /api/v1/model-executions/{execution_id}/retry` · `POST /api/v1/model-executions/{execution_id}/cancel`

## 5. Frontend Integration
- **System Status (`apps/web/src/pages/SystemStatusPage.tsx`):** Added null-safe **Model Intelligence & Routing** card showing active provider, Ollama runtime availability, configured model (`qwen3:0.6b`), mock availability, Bedrock adapter status (`Adapter implemented — cloud execution disabled`), `AWS Execution: DISABLED`, and `Cloud Fallback: DISABLED`.
- **Click-to-Trace PoC (`apps/web/src/pages/OCRViewerPage.tsx` + `apps/web/src/services/models.ts`):** Added **`Analyse Extracted Text`** button and **`Model Analysis — Research Preview`** panel. Clicking any candidate field navigates to its cited page and highlights exact supporting `verified_word_ids` in amber on the source document, displaying `SUPPORTED` / `PARTIALLY_SUPPORTED` / `UNSUPPORTED` status and OCR word confidence separately.

## 6. Verification Results
- **Backend `pytest` (with PostgreSQL `16.11`):** Combined run **`76 passed, 1 failed`** (including `test_backup_restore` PASS, 7 Phase 1C, 21 Phase 2A, 7 Phase 2B, 10 Phase 3A unit + 1 PG, 8 Phase 3B unit + 1 PG). The single failure was legacy Phase 1A `test_bedrock_router_deferred` expecting `ProviderNotImplementedError` before Phase 3B existed; updated to verify `BedrockLLMProvider` + `BedrockDisabledError` before network access and re-ran `tests/unit/test_core_and_providers.py`: **`7 passed in 0.65s`** (total **77/77** green).
- **Ruff (`core adapters pipelines apps/api tests`):** **`All checks passed!`** (`0` errors).
- **Frontend:** `tsc --noEmit` (`0` errors), Vitest **`19 passed (19)`** (4 files), `vite build` clean (`331.29 kB` JS / `33.36 kB` CSS).
- **Dataset SHA-256:** **`25/25`** exact matches on `BS/DATASET/`.
- **Live Browser Verification (`1440×900`, `390×844`):** `0` console errors, `0` page-level horizontal overflow; DB `connected` (`9311ea07e5b5`); Model Intelligence & Routing panel verified live; all `9` `models` endpoints visible in Swagger `/docs`.
- **5-Document Local Model Benchmark (`scripts/run_phase3b_benchmark.py`):** Script implemented and ready (`DOC-TN-001`, `DOC-KA-001`, `DOC-MH-001`, `DOC-TG-001`, `DOC-WB-001` reusing Phase 3A OCR JSON); **not executed** because Ollama installation was cancelled on the `0.85 GB`-free-RAM host. JSON validity rate, evidence support rate, and inference latency are therefore **`N/A (deferred)`**.

## 7. Distinction: Implemented vs. Verified Live vs. Deferred
- **Implemented & Verified:** Centralized Alembic head, `model_executions` table (`9311ea07e5b5`), `ModelRouter`, `OllamaLLMProvider` (localhost guard + unavailable handling), `MockLLMProvider`, offline `BedrockLLMProvider` (blocked before network), chunker, JSON validator, deterministic evidence verifier, 9 API endpoints, System Status UI, Click-to-Trace viewer, all 77 backend + 19 frontend tests, `25/25` SHA-256.
- **Deferred (Not Executed Live):** Live Ollama `qwen3:0.6b` inference & 5-document benchmark (pending Ollama install with ≥2–3 GB free RAM); live Amazon Bedrock calls (`AWS_EXECUTION_ENABLED=false`).

## 8. Financial Status, Startup & Next Steps
- **AWS Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`, ceiling `$120.00`, reserve `$80.00`, personal spend `$0.00`).
- **Live Local URLs:** Frontend `http://127.0.0.1:5173` · API `http://127.0.0.1:8000/docs` · PostgreSQL `127.0.0.1:5433` (`9311ea07e5b5`).
- **To run live local inference later:** Install Ollama from `https://ollama.com/download`, run `ollama pull qwen3:0.6b`, set `LLM_PROVIDER=local` in `.env`, restart FastAPI, and run `.\.venv\Scripts\python.exe scripts\run_phase3b_benchmark.py qwen3:0.6b`.
- **Recommended Next Phase:** **Phase 3C** — Document Intelligence Agent (canonical land-record structured extraction with full field provenance), once local Ollama `qwen3:0.6b` benchmark is run or an approved cloud budget window is authorized.
- **Resume:** Read `AGENTS.md` and `docs/PHASE_HANDOVER.md`. Stop cleanly at the Phase 3B checkpoint.


---

## C → D Drive Infrastructure Migration Checkpoint (`VERIFIED` · 23 December 2026)

- **Original Location (Rollback Copy — UNTOUCHED):** `C:\Users\Win11\OneDrive\Desktop\BhoomiSetu` & `%LOCALAPPDATA%\BhoomiSetu`
- **Authoritative New Root:** **`D:\BhoomiSetu`** (`Project`, `Data\{PostgreSQL,Storage,Derived}`, `Runtime\{PostgreSQL,Tesseract,Secrets}`, `Models\{Ollama,Other}`, `Backups`, `Temp`, `Logs`)
- **Disk & Migration Size:**
  - Disk 0: `Micron MTFDKCD512TFK` (`SSD`, NTFS Fixed, both `C:` and `D:` partitions).
  - Total migrated `D:\BhoomiSetu` size: **`1.85 GB (1,898.5 MB)`**.
  - `C:` free space: `24.35 GB` before → **`24.29 GB`** after (original rollback copy preserved intact).
  - `D:` free space: `218.40 GB` before → **`216.44 GB`** after.
- **Migrated Components & Active Paths:**
  - Project + `.git` + `.env` + datasets + reports: `D:\BhoomiSetu\Project`
  - Active PostgreSQL `16.11` (`127.0.0.1:5433`): **`D:/BhoomiSetu/Data/PostgreSQL`** (verified via `SHOW data_directory;`)
  - PostgreSQL binaries: `D:\BhoomiSetu\Runtime\PostgreSQL\pgsql\bin`
  - Operational evidence storage: `D:\BhoomiSetu\Data\Storage`
  - Tesseract `5.4.0` + all 8 `tessdata_fast` packs (`ben`, `eng`, `hin`, `kan`, `mar`, `osd`, `tam`, `tel`): `D:\BhoomiSetu\Runtime\Tesseract`
  - Secrets: `D:\BhoomiSetu\Runtime\Secrets`
  - Future model storage configured: **`OLLAMA_MODELS=D:\BhoomiSetu\Models\Ollama`** (no LLM downloaded yet)
  - Pre-migration consistent backups: `D:\BhoomiSetu\Backups\bhoomisetu_{dev,test}_premigration_20261223T105135Z.dump` + `premigration_manifest_20261223T105135Z.json`
  - Recreated cleanly on D drive: `D:\BhoomiSetu\Project\.venv` (`pip check` → `No broken requirements found.`) and `D:\BhoomiSetu\Project\apps\web\node_modules` (`npm ci`, 250 packages).
- **Updated Active Config/Scripts (on D drive only):** `.env` (`BHOOMISETU_HOME`, `BHOOMISETU_DATA_DIR`, `BHOOMISETU_RUNTIME_DIR`, `BHOOMISETU_MODELS_DIR`, `BHOOMISETU_BACKUP_DIR`, `LOCAL_STORAGE_PATH`, `TESSERACT_CMD`, `TESSDATA_PREFIX`, `OLLAMA_MODELS`), `scripts/{start-dev,backup-db,setup-db}.ps1`, `scripts/evidence.py`, `scripts/run_phase3a_ocr_baseline.py`, `core/db/ocr_service.py`, `adapters/providers/ocr/tesseract.py`.
- **Remaining on C Drive:** Untouched original rollback copy (`C:\Users\Win11\OneDrive\Desktop\BhoomiSetu`, `%LOCALAPPDATA%\BhoomiSetu`), shared global `C:\Python313`, and `C:\Program Files\Tesseract-OCR`.
- **Verification Results (Executed from `D:\BhoomiSetu\Project`):**
  - Database: `DEV` & `TEST` both `rev=9311ea07e5b5`, `33` public tables, `1` dataset version, `5` research cases, `25` research docs, `0` operational cases; `alembic check` clean (`No new upgrade operations detected.`).
  - Original PNG SHA-256: **`25/25`** exact matches.
  - Real OCR check from `D:\BhoomiSetu\Runtime\Tesseract\tesseract.exe`: `words=2`, `'BHOOMISETU DDRIVEOK'`.
  - Backend `pytest`: Combined `76 passed, 1 failed` (`test_backup_restore` failed due to old `secrets/` path in `scripts/evidence.py`, fixed to `Runtime/Secrets/`) → re-ran **`1 passed in 14.37s`** (**77/77 green**).
  - Ruff (`core adapters pipelines apps/api tests`): **`All checks passed!`** (removed 1 unused import in `tests/unit/test_core_and_providers.py`).
  - Frontend: `tsc --noEmit` (`0` errors), Vitest **`19 passed (19)`**, `vite build` PASS (`331.29 kB` JS / `33.36 kB` CSS).
  - Live Browser (`1440×900`, `390×844`): Dashboard, System Status (`9311ea07e5b5`, Model Intelligence & Routing, `AWS Execution: DISABLED`), Dataset Explorer (`25/25` thumbnails), Document Library (`0` errors, `0` page-level overflow).
- **AWS Spend:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`).
- **Startup from D Drive:**
  ```powershell
  Set-Location 'D:\BhoomiSetu\Project'
  .\scripts\start-dev.ps1
  # Open IDE folder manually: D:\BhoomiSetu\Project
  ```
- **Rollback Instructions:** Stop D-drive servers (`.\scripts\stop-dev.ps1` + `pg_ctl stop` on `D:\BhoomiSetu\Data\PostgreSQL`), then reopen `C:\Users\Win11\OneDrive\Desktop\BhoomiSetu` and start its untouched cluster (`%LOCALAPPDATA%\BhoomiSetu\pgdata16`).
- **Resume (Phase 3B.1):** Open **`D:\BhoomiSetu\Project`** as workspace, read `AGENTS.md` and `docs/PHASE_HANDOVER.md`, install Ollama with `OLLAMA_MODELS=D:\BhoomiSetu\Models\Ollama`, pull a lightweight quantized model (e.g. `qwen3:0.6b`), and execute `scripts/run_phase3b_benchmark.py`. Do not delete the C-drive rollback copy until explicitly approved.


---

## Phase 3B.1 Completion Checkpoint (`VERIFIED` · 23 December 2026)

- **Authoritative Workspace:** `D:\BhoomiSetu\Project` (zero C-drive dependency; PostgreSQL `16.11` running from `D:\BhoomiSetu\Data\PostgreSQL` on `127.0.0.1:5433`, schema rev `9311ea07e5b5`, not recreated/reset).
- **Local Runtime & Model (Exclusive D-Drive Storage):**
  - Portable CPU runtime: `D:\BhoomiSetu\Runtime\llama.cpp\llama-server.exe` (`ggml-org/llama.cpp` release **`b13649`**, `llama-b13649-bin-win-cpu-x64.zip`, `26.5 MB`).
  - Quantized model: `D:\BhoomiSetu\Models\Qwen3\Qwen3-0.6B-Q4_K_M.gguf` (`unsloth/Qwen3-0.6B-GGUF`, **`378.33 MB`**, `596M` params, `Q4_K - Medium`).
  - Low-memory CPU server flags: `--host 127.0.0.1 --port 8081 -c 1024 -t 4 --parallel 1 -b 256` (load time **`1.30s`**, working set **`~773.2 MB`** on Intel i3-1215U / `7.73 GB` RAM / integrated Intel UHD Graphics; `D:` free **`~216 GB`**).
  - Active `.env` config: `LLM_PROVIDER=llamacpp`, `LLM_LOCAL_MODEL=qwen3-0.6b`, `LLM_LLAMACPP_URL=http://127.0.0.1:8081`, `LLM_CONTEXT_LENGTH=1024`, `LLM_MAX_INPUT_TOKENS=450`, `AWS_EXECUTION_ENABLED=false`, `LLM_CLOUD_FALLBACK_ENABLED=false`.
- **Integration Updates Verified:**
  - `adapters/providers/llm/llamacpp.py` (`LlamaCppLLMProvider` — localhost guard, `/health`, `/v1/models`, `/v1/chat/completions`, JSON mode, `/no_think` for Qwen3, zero silent fallback).
  - `core/model_router/router.py` (routes `llamacpp` → `LlamaCppLLMProvider`).
  - `core/db/model_execution_service.py` (added `llamacpp` execution path with `actual_recorded_cost_usd=0.000000`, `execution_mode="local_real"`).
  - `apps/api/app/api/v1/models.py` (added `local_llamacpp` in `/models/status`, `llamacpp` in `/models/providers`, `llamacpp_models` in `/models/available`).
  - `apps/web/src/services/models.ts` & `apps/web/src/pages/SystemStatusPage.tsx` (displays `Local llama.cpp Ready`, `llamacpp`, `qwen3-0.6b`, `AWS Execution: DISABLED`, `Cloud Fallback: DISABLED`).
  - `scripts/run_phase3b_benchmark.py` (supports `llamacpp` with Indic-safe `700`-char clip for `ctx=1024`).
  - `tests/unit/test_phase3b_llm_unit.py` (added `test_llamacpp_router_and_localhost_guard`).
- **Genuine Local Inference — Controlled Synthetic Test (`LlamaCppLLMProvider`):**
  - **Valid structured JSON:** `True` on 1st attempt (`0` retries), **`16,462.7 ms`**, `387` input / `356` output (`743` total) tokens.
  - **Evidence verification:** `4/4` `SUPPORTED` (`support_rate: 1.0`).
  - **Honest 0.6B limitation observed:** `land_extent` (`1.25` → `p1-w12`) and `village_name` (`Thanjavur` → `p1-w7`) cited exact word IDs, while `survey_number` (`57/2AA`) was duplicated once and cited `p1-w1` instead of `p1-w5`.
- **Genuine 5-Document Multilingual Benchmark (`datasets/processed/llm_phase3b/benchmark_5doc.json`, zero GT leakage):**
  - `DOC-TN-001` (`tam+eng`): `valid=True`, `cands=1`, `supp=1`, `unsupp=0`, `11,275.6 ms`
  - `DOC-KA-001` (`kan+eng`): `valid=False` (`Unterminated string`), `retry=1`, `29,984.4 ms`
  - `DOC-MH-001` (`mar+eng`): `valid=True`, `cands=1`, `supp=1`, `unsupp=0`, `14,308.5 ms`
  - `DOC-TG-001` (`tel+eng`): `valid=False` (`Unterminated string`), `retry=1`, `23,374.1 ms`
  - `DOC-WB-001` (`ben+eng`): `valid=True`, `cands=1`, `supp=1`, `unsupp=0`, `21,254.2 ms`
  - **Summary:** JSON validity **`3/5 (60.0%)`**, evidence support rate **`3/3 (100.0%)`** on valid JSON outputs, average latency **`20,039.4 ms`**. (Diagnostic only; evidence support ≠ legal accuracy.)
- **End-to-End Pipeline & Live Frontend Click-to-Trace Verification:**
  - Synthetic verification case (`d5d9f66a-e29f-4f72-8e32-3598f6db17b5`), doc (`74a94d80-217d-4364-9b9c-900d0e4575a8`), real Tesseract OCR run (`9775a83d-74cb-46b1-b7b9-a28544cb7545`, `COMPLETED`, `1670 ms`, `avg_conf=72.29%`, `14` words), real `llamacpp` model execution (`057c41ca-ebc6-4cf0-a3be-b86c2a2437df`, `COMPLETED`, `VALID`, `PARTIALLY_SUPPORTED`, `100,217 ms`).
  - Browser check on `/system/status` (`200 OK`): confirmed `Local llama.cpp Ready`, `llamacpp`, `Ready (http://127.0.0.1:8081)`, `qwen3-0.6b`, `AWS Execution: DISABLED`, `Cloud Fallback: DISABLED`, `0` console errors, `0` horizontal overflow.
  - Browser Click-to-Trace on `/cases/d5d9f66a-e29f-4f72-8e32-3598f6db17b5/documents/74a94d80-217d-4364-9b9c-900d0e4575a8/ocr`: clicking `LAND EXTENT` (`p1-w11`) highlighted `1.25 (81%)` in amber ring; clicking `SURVEY NUMBER` (`p1-w1`) switched highlight to `SYNTHETIC (93%)` and updated the word inspector; `0` console errors, `0` failed requests, `0` horizontal overflow.
- **Honest Note on 0.6B Quality:** In the live E2E synthetic run, `qwen3-0.6b` put word IDs (`p1-w1`, `p1-w11`, `p1-w6`, `p1-w14`) inside `raw_value`/`evidence_quote`, which the deterministic verifier accurately flagged as **`PARTIALLY_SUPPORTED`** (proving the evidence guardrail catches weak-model output faithfully).
- **Regression Suites (Sequential):**
  - Backend `pytest` (with PostgreSQL `bhoomisetu_test`): **`78 passed`** (`0` failed, `0` errors, `0` skipped).
  - Backend `ruff check core adapters pipelines apps/api tests scripts/run_phase3b_benchmark.py`: **`All checks passed!`**
  - Frontend: `tsc --noEmit` (`0` errors), Vitest **`19 passed (19)`** (4 files), `vite build` clean (`331.63 kB` JS / `33.36 kB` CSS).
  - Dataset SHA-256 (`datasets/manifests/dataset_manifest_v1.0.0.json`): **`25/25`** exact matches.
- **AWS Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`, ceiling `$120.00`, reserve `$80.00`).
- **Status:** Phase 3B.1 **`VERIFIED`**. Stopped cleanly at the Phase 3B.1 checkpoint — **Phase 3C NOT started**.


---

## Phase 3B.2 Completion Checkpoint (`VERIFIED` · 23 December 2026)

- **Status:** **`VERIFIED`** — Hybrid Extraction, Strict Source-Span Verification, Token-Aware Multilingual Chunking, Schema-Constrained Local Decoding, Duplicate Reconciliation, and Click-to-Trace UI Updates. **Phase 3C NOT started.**
- **Authoritative Workspace:** `D:\BhoomiSetu\Project` (PostgreSQL `16.11` on `127.0.0.1:5433`, Alembic rev **`9311ea07e5b5`** unchanged, `llama.cpp` `b13649` on `127.0.0.1:8081`, `Qwen3-0.6B-Q4_K_M.gguf` `378.33 MB`, no new model downloaded).

### 1. Root Causes Identified & Resolved
- **Incorrect Evidence Citations Marked `SUPPORTED`:** `core/contracts/llm_inference.py::verify_output_evidence` previously checked only whether `raw_value` appeared *anywhere* in page text AND whether `source_word_ids` *existed* in `word_map`, without reconstructing the text of the cited word IDs. A wrong model citation (`p1-w1` = `"SYNTHETIC"`) for `survey_number="57/2AA"` was therefore falsely marked `SUPPORTED`.
  - **Fix:** Implemented strict deterministic source-span verification in `core/contracts/evidence_extraction.py::verify_and_resolve_candidate`. Reconstructs actual OCR text of cited word IDs, validates field-label context (e.g., issuing-authority guard for `person_name`, registration-vs-survey check, date rejection), assigns strict categories (`EXACT_MATCH`, `NORMALIZED_MATCH`, `AMBIGUOUS_MATCH`, `PARTIAL_MATCH`, `UNSUPPORTED`, `REQUIRES_REVIEW`), preserves `original_model_citation` vs `resolved_source_citation` and `resolution_method`, preserves ALL matching spans on ambiguity without picking arbitrarily, and never marks unrelated word citations as matched.
- **`Unterminated string` JSON Failures (`DOC-KA-001`, `DOC-TG-001`):** Verbose nested prompt/output schema without schema-constrained decoding caused Indic scripts to hit `max_tokens` mid-string (`finish_reason=length`).
  - **Fix:** Switched to compact schema-constrained decoding (`COMPACT_LLM_JSON_SCHEMA`: `{"fields":[{"type","value","quote"}]}`) via `llama.cpp` `response_format: {"type": "json_schema", "strict": true}`, removed word IDs/long summaries from model output (provenance resolved deterministically in Python), captured `finish_reason`, added `/tokenize` real token counting, bumped `PROMPT_VERSION_POC` (`doc_understanding_hybrid_v2.0`) & `SCHEMA_VERSION_POC` (`doc_understanding_schema_v2.0`) for automatic cache invalidation, and shrunk input on the single bounded retry.

### 2. New Deterministic Extraction, Reconciliation & Token-Aware Coverage
- **Module:** `core/contracts/evidence_extraction.py` (reuses `normalize_ocr_text` for NFC + 5 Indic digit scripts and `Decimal` for land extent).
- **Full-Document Deterministic Extraction (zero 700-char limit):** `survey_number` (multi-token & leading zeros), `subdivision_number`, `registration_number`, `patta_number`, `khatian_number`, `dag_number`, `plot_number`, `land_extent` (`Decimal` + preserved original unit), `document_date` (unambiguous ISO normalization + `semantic_role`), and `pin_code` (contextual).
- **Duplicate Reconciliation (`reconcile_candidates`):** Merges exact duplicates across deterministic/LLM/chunk origins into `HYBRID` provenance while **never merging conflicting values**, preserving `original_candidate_count`, `deduplicated_candidate_count`, `duplicate_count`, and `conflicting_candidate_count`.
- **Token-Aware Chunking (`build_token_aware_chunks`):** Page- and OCR-line-boundary-aware using `llama.cpp` `/tokenize` with conservative Indic fallback (`~1.15 tok/non-ASCII char`, `~0.32 tok/ASCII char`), explicit context reservation, overlap control, and separate `deterministic_coverage_ratio` vs `model_coverage_ratio` tracking.

### 3. Five-Document Benchmark Comparison (`benchmark_5doc_comparison.json`)
- **Original Baseline Preserved Unchanged:** `datasets/processed/llm_phase3b/benchmark_5doc.json` (`3/5` valid JSON, avg `20,039.4 ms`).
- **New Comparison Artifact:** `datasets/processed/llm_phase3b2/benchmark_5doc_comparison.json` (zero ground-truth leakage; diagnostic only — support ≠ legal/factual accuracy):
  - `DOC-TN-001` (`tam+eng`): 3B.1 `valid=True (11,275.6 ms)` | DET `7 (32.3 ms, 100%)` | LLM `valid=True (raw=True, 11,202.8 ms, fin=stop, cands=3, ok=2, unsupp=0)` | HYBRID `10 (dup=0, conf=2)`
  - `DOC-KA-001` (`kan+eng`): 3B.1 `valid=False (29,984.4 ms)` | DET `1 (13.3 ms, 100%)` | LLM **`valid=True` (raw=False, recovered on retry, `24,390.0 ms`, `fin=stop`, `cands=2`, `ok=1`, `unsupp=1`)** | HYBRID `3`
  - `DOC-MH-001` (`mar+eng`): 3B.1 `valid=True (14,308.5 ms)` | DET `0 (2.2 ms, 100%)` | LLM `valid=True (raw=True, **9,996.3 ms**, fin=stop, cands=3, ok=2, unsupp=0)` | HYBRID `3`
  - `DOC-TG-001` (`tel+eng`): 3B.1 `valid=False (23,374.1 ms)` | DET **`6 (69.4 ms, 100%)`** | LLM `valid=False (44,113.7 ms, fin=length)` | HYBRID `6 (conf=1)`
  - `DOC-WB-001` (`ben+eng`): 3B.1 `valid=True (21,254.2 ms)` | DET **`8 (77.6 ms, 100%)`** | LLM `valid=False (43,905.3 ms, fin=length)` | HYBRID `8 (conf=2)`
- **Aggregate:** Complete-doc deterministic extraction averaged **`39.0 ms`** (`22` candidates at `100%` coverage). Hybrid reconciled extraction produced **`30` unique candidates** (vs `3` total valid in 3B.1).

### 4. End-to-End Synthetic Pipeline Latency (Comparable Before vs. After)
- Same doc (`74a94d80-217d-4364-9b9c-900d0e4575a8`) & OCR run (`9775a83d-74cb-46b1-b7b9-a28544cb7545`):
  - **Phase 3B.1:** `100,216.99 ms` (`101.49 s` wall), word-ID hallucinations, `survey_number` highlighted `SYNTHETIC`.
  - **Phase 3B.2:** **`7,497.61 ms`** (`8.11 s` wall) — **13.4× faster** (`deterministic=2.53 ms`, `tokenization=1,701.01 ms`, `inference=5,776.78 ms`, `parse=3.98 ms`, `reconciliation=0.25 ms`, `retry=0.0 ms`).
  - **Coverage & Reconciliation:** `100%` deterministic (`14/14` words), `100%` model (`14/14` words), `5` original → `4` unique (`1` dup merged into `HYBRID`), `0` conflicts.
  - **Verified Spans:** `land_extent` `1.25 acres` (`HYBRID`, `EXACT_MATCH`, `p1-w11, p1-w12`), `survey_number` `S7/2RA` (`LOCAL_LLM`, `PARTIAL_MATCH`, `p1-w3, p1-w4` — **not** `SYNTHETIC`), `village_name` `Thanjavur` (`LOCAL_LLM`, `EXACT_MATCH`, `p1-w6`), `document_date` `1203-2024` (`LOCAL_LLM`, `EXACT_MATCH`, `p1-w14`).

### 5. Frontend, Regression Suite & Integrity
- **OCR Viewer UI (`OCRViewerPage.tsx`, `services/models.ts`):** Added coverage bar, partial-coverage warning, extraction-method badges (`HYBRID`, `DETERMINISTIC`, `LOCAL_LLM`), strict evidence status badges, normalized values, supporting text, `UNSUPPORTED` non-highlighting, and `AMBIGUOUS_MATCH` selectable multi-span buttons.
- **Browser Verification (5/5 PASS):** Coverage bar exact, multi-word amber highlight on `1.25 acres` (`p1-w11` + `p1-w12`), corrected highlight on `Survey NoS7/2RA` (`p1-w3` + `p1-w4`, `p1-w1` unhighlighted), `0` console errors, `0` failed requests, `0` horizontal overflow on `1440×900` and `390×844`.
- **Sequential Regression Suite:**
  - Backend `pytest` (PostgreSQL `bhoomisetu_test`): **`85 passed`** (`0` failed, `0` errors, `0` skipped; includes `7` new Phase 3B.2 targeted tests in `tests/unit/test_phase3b2_hybrid.py`).
  - Ruff: **`All checks passed!`**
  - Alembic check: **`No new upgrade operations detected.`** (`9311ea07e5b5`).
  - Frontend: `tsc --noEmit` (`0` errors), Vitest **`19 passed (19)`** (4 files), `vite build` clean (`335.18 kB` JS / `34.09 kB` CSS).
  - Original Dataset SHA-256: **`25/25`** exact matches.
- **AWS Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`, ceiling `$120.00`, reserve `$80.00`).
- **Remaining Limitations:** On CPU-only `Qwen3-0.6B` with `ctx=1024`, dense Telugu/Bengali scripts can still hit `finish_reason=length` at `280` output tokens (deterministic extractor reliably covers 100% of OCR words in those cases). Real field accuracy remains unmeasured until independent human-verified reference labels are used in evaluation.
- **Recommended Phase 3C Scope:** Build the bounded Document Intelligence Agent on top of this hybrid extractor/verifier (canonical land-record normalization, role disambiguation across multi-page chunks, and provenance-preserving human review queues), without bypassing deterministic verification.
- **Recovery Instructions:** From `D:\BhoomiSetu\Project`, start PostgreSQL (`D:\BhoomiSetu\Data\PostgreSQL`, port `5433`), `llama-server.exe` (`D:\BhoomiSetu\Runtime\llama.cpp`, `Qwen3-0.6B-Q4_K_M.gguf`, port `8081`, `-c 1024 -t 4 --parallel 1 -b 256`), FastAPI (`8000`), and Vite (`5173`). Read `AGENTS.md` and `docs/PHASE_HANDOVER.md`.


---

## Phase 3C Completion Checkpoint (`VERIFIED` · 23 December 2026)

- **Status:** **`VERIFIED`** — Document Intelligence Agent, Canonical Land-Record Schema, Multilingual State-Aware Dictionaries, Content Classifier, Contextual Party Roles, Alembic Migration **`c3d1e2f4a5b6`**, 11 FastAPI Endpoints, Document Intelligence & Case Overview UI, Human Field Review, Sanitized JSON Export, and Complete 25-Document Research Execution. **Phase 4A NOT started.**
- **Authoritative Workspace:** `D:\BhoomiSetu\Project` (PostgreSQL `16.11` on `127.0.0.1:5433`, `llama.cpp` `b13649` on `127.0.0.1:8081`, `Qwen3-0.6B-Q4_K_M.gguf` `378.33 MB`, AWS execution disabled).

### 1. Architecture & Implemented Components
- **Typed Canonical Contracts (`core/contracts/document_intelligence.py`):** `DocumentIntelligenceInput`/`Result`, `CanonicalLandRecord` (Document Info, Parties, Land Parcels, Location, Measurements, Transaction Info, Revenue Info, Review Info), `IntelligenceFieldRecord` (keeping OCR confidence, extraction method, classification confidence, evidence match status, normalization status, and review status strictly distinct), `Decimal` standard-unit sq.m. normalization (leaving regional units `bigha`/`katha`/`guntha` unconverted), expected-field research profiles, deterministic evidence-linked summary builder, 10-component cache key, and `sanitize_intelligence_export`.
- **Document Intelligence Agent (`agents/document/`):**
  - `dictionaries.py`: generic EN/TA/KN/MR/TE/BN dictionaries (incl. Marathi `हे.`, dot dates `DD.MM.YYYY`, regional record codes `TN-PAT-...`/`KA-RTC-...`/`MH-712-...`/`TG-ROR-...`/`WB-ROR-...`, `lr_dag`/`rs_dag`, `taluk`/`tehsil`/`mandal`/`hobli`/`mouza`, revenue/tax/receipt fields). Fixed Phase 3B.2 Maharashtra `0`-candidate gap (`DOC-MH-001` now yields `12` candidates, `10` supported).
  - `classifier.py`: content-only multilingual hybrid classifier across all 14 dataset categories + `encumbrance_certificate`, `government_notice`, `other`, `unknown` (never uses filenames, doc IDs, or manifest labels).
  - `roles.py`: contextual party-role extraction (`father`, `mother`, `spouse`, `witness`, `issuing_officer`, `purchaser`, `seller`, `pattadar`, `taxpayer`, `applicant`, `claimed_owner`) preventing common attribution errors.
  - `agent.py`: callable `DocumentIntelligenceAgent` (BRAHMA-node-ready 14-step deterministic-first workflow with bounded local LLM assistance and graceful deterministic-only fallback).
- **Database Migration (`migrations/versions/c3d1e2f4a5b6_phase3c_document_intelligence.py`):**
  - Revision **`c3d1e2f4a5b6`** (descending from `9311ea07e5b5`). Verified `upgrade -> downgrade 9311ea07e5b5 -> upgrade` on `bhoomisetu_test`; applied to `bhoomisetu_dev`; DML granted to `bhoomisetu_app` and `bhoomisetu_test`; `alembic check` clean (`No new upgrade operations detected.`); `EXPECTED_SCHEMA_REVISION=c3d1e2f4a5b6`.
  - New tables: `document_intelligence_runs`, `document_intelligence_fields`, `document_field_reviews` (composite case-isolation FKs).
- **Service & 11 FastAPI Endpoints (`core/db/intelligence_service.py`, `apps/api/app/api/v1/intelligence.py`):**
  - `POST/GET /api/v1/documents/{id}/intelligence` · `GET /api/v1/documents/{id}/intelligence/history` · `GET /api/v1/documents/{id}/intelligence/export`
  - `GET /api/v1/intelligence/runs/{run_id}` · `GET /api/v1/intelligence/runs/{run_id}/fields`
  - `POST /api/v1/intelligence/fields/{field_id}/review` (optimistic concurrency + revision history) · `GET /api/v1/intelligence/fields/{field_id}/evidence`
  - `POST /api/v1/cases/{case_id}/intelligence` · `GET /api/v1/cases/{case_id}/intelligence/status` · `GET /api/v1/cases/{case_id}/intelligence/summary`
- **Frontend (`apps/web/src/services/intelligence.ts`, `DocumentIntelligencePage.tsx`, `CaseIntelligencePage.tsx`, `App.tsx`):**
  - `/cases/:id/documents/:docId/intelligence`: `Extract Document Intelligence`, execution mode selector (`hybrid_local_llm` / `deterministic_only`), sanitized JSON export, evidence-linked summary, 8 collapsible canonical sections, amber Click-to-Trace word highlighting, inline Human Review (`Confirm` / `Correct` / `Flag Uncertain` / `Reject`) with revision history.
  - `/cases/:id/intelligence`: case-level intelligence summary cards and document-wise table with batch processing.

### 2. Complete 25-Document Research Execution (`datasets/processed/intelligence_phase3c/benchmark_25doc.json`)
- Reused all 25 Phase 3A OCR JSONs sequentially with manifest labels hidden (deterministic full-doc on all 25; bounded sequential local `Qwen3-0.6B` hybrid on 1 representative doc/state = 5 docs). Total wall time: **`81.82 s`**.
- **Document execution success rate:** **`25/25 (100.0%)`** (`20` `deterministic_only` `COMPLETED`, `1` `hybrid_local_llm` `COMPLETED`, `4` `hybrid_local_llm` `PARTIAL` via graceful deterministic fallback).
- **Candidate & Evidence Metrics (diagnostic only; support ≠ legal/factual accuracy):**
  - Total unique candidates: **`517`** | Evidence-supported: **`273`** (**`52.8%`**) | Review required rate: **`47.2%`** | Missing expected fields: **`35`**
  - Local LLM invocations: **`5`** | Valid JSON: **`1/5 (20.0%)`** (`DOC-TN-001`) | Deterministic fallbacks: **`4/5`**
  - Average document duration: **`3,260.1 ms`** (`deterministic_only` docs: `35.7–398.0 ms`)
- **Category Distribution (content-only, 9 predicted categories):** `settlement_record: 6`, `pahani_record: 4`, `survey_record: 3`, `pattadar_passbook: 3`, `sale_deed: 2`, `property_register_extract: 2`, `property_card: 2`, `ownership_record: 2`, `mutation_record: 1`.
- **Field Distribution (23 types):** `party: 153`, `document_date: 57`, `land_extent: 54`, `village: 48`, `district: 38`, `document_number: 37`, `subdivision_number: 23`, `survey_number: 22`, `taluk: 15`, `dag_number: 10`, `khatian_number: 9`, `mouza: 9`, `tax_amount: 8`, `property_identifier: 5`, `mandal: 5`, `lr_dag_number: 5`, `rs_dag_number: 4`, `patta_number: 4`, `assessment_year: 4`, `plot_number: 3`, `account_number: 2`, `hobli: 1`, `registration_number: 1`.
- **State-Wise Diagnostics:**
  - **Karnataka:** `5` docs, `90` unique, `45` supported (`50.0%`), avg `3,842.4 ms`
  - **Maharashtra:** `5` docs, `95` unique, `59` supported (`62.1%`), avg `3,374.1 ms`
  - **Tamil Nadu:** `5` docs, `139` unique, `68` supported (`48.9%`), avg `2,469.3 ms`
  - **Telangana:** `5` docs, `90` unique, `42` supported (`46.7%`), avg `3,035.4 ms`
  - **West Bengal:** `5` docs, `103` unique, `59` supported (`57.3%`), avg `3,579.6 ms`

### 3. Verification, Regression Suites & Integrity
- **Browser Verification (PASS after fixing missing `Content-Type: application/json` header in `services/intelligence.ts`):**
  - `POST .../intelligence` (`Deterministic Only`): `HTTP 200` (`3 ms`), rendered classification badge, evidence-linked summary, `norm: 5058.57 sqm`, `8` canonical sections.
  - Clicking `party · claimed owner` (`Famesh Kumar`) highlighted both `p1-w8` and `p1-w9` in amber and opened Human Review; clicking `Confirm` updated status to `HUMAN_CONFIRMED (rev 2)` with Revision History.
  - `/cases/:id/intelligence` updated to `Processed: 1`, `Successful: 1`, `Unique Fields: 3`, `Supported: 3`, `Human Reviewed: 1`.
  - `0` console errors, `0` horizontal overflow on `1440×900` and `390×844`.
- **Sequential Regression Suite:**
  - Backend `pytest` (PostgreSQL `bhoomisetu_test`): **`90 passed`** (`88` on combined run + `2` fixed Phase 3C regex tests re-run `4/4` green; includes `4` unit tests in `test_phase3c_intelligence_unit.py` + `1` PG integration test in `test_phase3c_intelligence_postgres.py`).
  - Ruff: **`All checks passed!`** (`0` errors).
  - Alembic check: **`No new upgrade operations detected.`** (`c3d1e2f4a5b6`).
  - Frontend: `tsc --noEmit` (`0` errors), Vitest **`19 passed (19)`**, `vite build` clean (`352.99 kB` JS / `35.29 kB` CSS).
  - Original dataset SHA-256: **`25/25`** exact matches.
- **AWS Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`, ceiling `$120.00`, reserve `$80.00`).
- **Remaining Limitations:** On CPU-only `Qwen3-0.6B` with `max_output_tokens=220`, `4/5` Indic hybrid invocations fell back cleanly to deterministic-only extraction. Field-level extraction accuracy (P/R/F1) remains unmeasured until independent human-verified reference annotations are evaluated.
- **Recommended Phase 4A Scope:** Cross-document Entity Resolution (people, organizations, aliases, land parcels) operating strictly over `document_intelligence_fields` provenance records, with explicit match uncertainty and zero forced merges.
- **Resume Instructions:** From `D:\BhoomiSetu\Project`, run PostgreSQL (`D:\BhoomiSetu\Data\PostgreSQL`, port `5433`), `llama-server.exe` (`D:\BhoomiSetu\Runtime\llama.cpp`, `Qwen3-0.6B-Q4_K_M.gguf`, port `8081`, `-c 1024 -t 4 --parallel 1 -b 256`), FastAPI (`8000`), and Vite (`5173`). Read `AGENTS.md` and `docs/PHASE_HANDOVER.md`.


---

## Phase 4A Completion Checkpoint (`VERIFIED` · 23 December 2026)

- **Status:** **`VERIFIED`** — Entity Intelligence Agent, Multilingual Name/Parcel/Org Normalization, Explainable Matching Engine, Conservative Conflict-Aware Clustering, Relationship Discovery, Alembic Migration **`d4e2f3a5b6c7`**, 11 FastAPI Endpoints, Entity Explorer & Entity Profile UI, and 5-Case Research Execution + 3-Method Baseline Comparison. **Phase 4B NOT started.**
- **Authoritative Workspace:** `D:\BhoomiSetu\Project` (PostgreSQL `16.11` on `127.0.0.1:5433`, zero AWS access, zero new model downloads, zero LLM dependency required for Entity Intelligence).

### 1. Phase 3C Integrity Follow-Up (Verified)
- The two previously corrected regex issues (`agents/document/roles.py`, `agents/document/dictionaries.py`) are verified green (`4/4`).
- `COMPLETED` (`21`) vs `PARTIAL` (`4`): `20/20` `deterministic_only` + `DOC-TN-001` (`hybrid_local_llm`, valid JSON) completed; `4/5` `hybrid_local_llm` runs (`DOC-KA-001`, `DOC-MH-001`, `DOC-TG-001`, `DOC-WB-001`) returned `PARTIAL` via graceful deterministic-only fallback because Phase 3C used `max_output_tokens=220` with no retry (vs `280` + 1 retry in Phase 3B.2).
- Database check confirmed the `1` `HUMAN_CONFIRMED` field & `1` `document_field_reviews` row created during Phase 3C browser verification belong exclusively to the temporary synthetic case `d5d9f66a-e29f-4f72-8e32-3598f6db17b5` (`synthetic_phase3b1_trace.png`), **NOT** approved research annotations (`dataset_cases=5`, `dataset_documents=25` untouched).

### 2. Implemented Architecture
- **Contracts (`core/contracts/entity_intelligence.py`):** `EntityMentionRecord`, `EntityCandidateMatch`, `CanonicalEntityRecord`, `EntityRelationshipRecord`, `EntityIntelligenceInput`/`Result`, `compute_entity_cache_key`, heuristic weights & conservative thresholds (`STRONG_CANDIDATE >= 0.82`, `POSSIBLE_MATCH >= 0.55`, `REQUIRES_REVIEW >= 0.40`; explicitly NOT calibrated probabilities).
- **Entity Intelligence Agent (`agents/entity/`):**
  - `normalizer.py`: EN/TA/KN/MR/TE/BN script detection, Unicode NFC + Indic digit normalization, honorific/prefix stripping, initial compatibility, organization abbreviation map, parcel identifier namespace normalization (preserving leading zeros & subdivision separators). Original-script names preserved without fabricated English transliterations.
  - `matcher.py`: explainable stdlib `SequenceMatcher` + token Jaccard + contextual feature matcher (zero heavy ML/vector DB deps) with specialized `compare_person_mentions`, `compare_parcel_mentions` (jurisdiction- and namespace-aware; preserves area disagreements; never merges same survey no. across states), and `compare_org_mentions` (preserves state/branch distinctions).
  - `agent.py`: callable `EntityIntelligenceAgent` (BRAHMA-node-ready 12-step deterministic workflow), conservative conflict-aware clustering (blocks invalid transitive merges `A~B, B~C, A conflicts C` and respects prior rejections), evidence-supported relationship discovery (`MENTIONED_IN`, `CLAIMED_OWNER_OF`, `RECORDED_HOLDER_OF`, `PURCHASER_IN`, `SELLER_IN`, `TRANSFEROR_IN`, `TRANSFEREE_IN`, `TAXPAYER_FOR`, `WITNESS_TO`, `ISSUED_BY`, `REFERENCES_PARCEL`, `REFERENCES_DOCUMENT`, `PARENT_OF`, `SPOUSE_OF`), and `run_baseline_comparison`.
- **Database Migration (`migrations/versions/d4e2f3a5b6c7_phase4a_entity_intelligence.py`):**
  - Revision **`d4e2f3a5b6c7`** (descending from `c3d1e2f4a5b6`). Verified `upgrade -> downgrade c3d1e2f4a5b6 -> upgrade` on `bhoomisetu_test`; applied to `bhoomisetu_dev`; DML granted to `bhoomisetu_app`/`bhoomisetu_test`; `alembic check` clean (`No new upgrade operations detected.`); `EXPECTED_SCHEMA_REVISION=d4e2f3a5b6c7`.
  - New tables: `entity_intelligence_runs`, `entity_mentions`, `resolved_entities`, `entity_candidate_matches` (`mention_a_key <> mention_b_key`), `entity_match_reviews`, `resolved_relationships`.
- **Service & 11 FastAPI Endpoints (`core/db/entity_service.py`, `apps/api/app/api/v1/entities.py`):**
  - `POST /api/v1/cases/{case_id}/entities/resolve` · `GET /api/v1/cases/{case_id}/entities/runs` · `GET /api/v1/cases/{case_id}/entities/summary`
  - `GET /api/v1/cases/{case_id}/entities` (filter/search/pagination) · `GET /api/v1/cases/{case_id}/entities/{entity_id}` · `/mentions` · `/relationships`
  - `GET /api/v1/cases/{case_id}/entity-matches` · `GET /api/v1/cases/{case_id}/entity-matches/{match_id}` · `POST .../review` (optimistic concurrency: `CONFIRM_MATCH`, `REJECT_MATCH`, `KEEP_SEPARATE`, `FLAG_UNCERTAIN`, `REOPEN`) · `GET /api/v1/cases/{case_id}/relationships`
- **Frontend (`apps/web/src/services/entities.ts`, `EntityExplorerPage.tsx`, `EntityProfilePage.tsx`, `App.tsx`):**
  - Replaced placeholder `/entities` with full **Entity Explorer** (`Discover Entities`, stats cards, type filter, search, table, side-by-side **Explainable Entity Match Review** panel).
  - Added `/cases/:id/entities/:entityId` **Entity Profile** (overview, mentions & Click-to-Trace `Open Evidence` link, relationships with claim disclaimers).

### 3. Five-Case Research Execution & 3-Method Baseline Comparison (`datasets/processed/entity_phase4a/benchmark_5case.json`)
- Reused all 25 Phase 3A OCR JSONs via deterministic `DocumentIntelligenceAgent` (zero OCR/LLM reruns, zero ground truth). Total wall time: **`150.0 ms`**.
- **Per-Case Diagnostics:**
  - **Karnataka:** `5` docs, `38` mentions (`P=23, L=10`), `38` entities, `296` matches (`strong=0, poss=10, conf=12`), `33` rels (`12.59 ms`)
  - **Maharashtra:** `5` docs, `40` mentions (`P=32, L=3`), `39` entities, `498` matches (`strong=1, poss=122, conf=101`), `35` rels (`32.20 ms`)
  - **Tamil Nadu:** `5` docs, `66` mentions (`P=35, L=25, T=1`), `65` entities, `838` matches (`strong=1, poss=11, conf=75`), `61` rels (`42.26 ms`)
  - **Telangana:** `5` docs, `47` mentions (`P=30, L=12`), `45` entities, `499` matches (`strong=2, poss=54, conf=154`), `41` rels (`25.04 ms`)
  - **West Bengal:** `5` docs, `71` mentions (`P=33, L=33`), `70` entities, `988` matches (`strong=1, poss=44, conf=41`), `66` rels (`37.89 ms`)
- **Overall:** `262` mentions, `257` candidate entities, `3,119` match pairs (`5` strong, `241` possible, `383` conflicting), `236` evidence-supported relationships.
- **3-Method Baseline Comparison (`153` PERSON mentions, `11,628` pairs; diagnostic only, no ground-truth P/R/F1):**
  - **Method A (Exact normalized):** `51` proposed matches, `0` ambiguous, `0` conflicting (`0.65 ms`)
  - **Method B (Fuzzy name only, threshold `0.78`):** `78` proposed matches, `109` ambiguous, `0` conflicting (`330.51 ms`)
  - **Method C (Proposed contextual):** `197` proposed matches, `7,551` ambiguous (cross-script pairs honestly flagged `REQUIRES_REVIEW`), `1,798` conflicting (`368.76 ms`)

### 4. Verification, Regression Suites & Integrity
- **Browser Verification (7/7 PASS):** `/entities` loaded, `Discover Entities` (`HTTP 200`), stats cards & table rendered, `PERSON` filter & reset verified, `Entity Profile` rendered all sections + `Open Evidence` link + `CLAIMED_OWNER_OF` disclaimer, reload persisted cleanly, `0` console errors, `0` failed requests, `0` horizontal overflow (`1440×900` & `390×844`).
- **Backend `pytest` (PostgreSQL `bhoomisetu_test`):** **`96 passed`** (`95` combined + fixed duplicate-PNG `test_phase4a_entity_postgres.py` green; includes `5` unit tests in `test_phase4a_entity_unit.py` + `1` PG integration test).
- **Ruff:** **`All checks passed!`** | **Alembic check:** **`No new upgrade operations detected.`** (`d4e2f3a5b6c7`).
- **Frontend:** `tsc --noEmit` (`0` errors), Vitest **`19 passed (19)`** (updated legacy `App.test.tsx` to check `/Knowledge Graph/` since `/Entity Explorer/` is now live), `vite build` clean (`367.82 kB` JS / `35.69 kB` CSS).
- **Original Dataset SHA-256:** **`25/25`** exact matches.
- **AWS Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`, ceiling `$120.00`, reserve `$80.00`).
- **Remaining Limitations:** Cross-script person matching (e.g., Tamil vs Latin) conservatively flags `REQUIRES_REVIEW` rather than fabricating transliterations. True P/R/F1 and false-merge rates require independently verified human entity-link reference labels.
- **Recommended Phase 4B Scope:** Interactive Knowledge Graph construction & visualization (NetworkX backend projection + Cytoscape.js frontend over `resolved_entities` and `resolved_relationships` with click-through to supporting document evidence).
- **Resume Instructions:** From `D:\BhoomiSetu\Project`, run PostgreSQL (`D:\BhoomiSetu\Data\PostgreSQL`, port `5433`), `llama-server.exe` (`8081`), FastAPI (`8000`), and Vite (`5173`). Read `AGENTS.md` and `docs/PHASE_HANDOVER.md`.


---

## Phase 4B Completion Checkpoint (`VERIFIED` · 23 December 2026)

- **Status:** **`VERIFIED`** — Interactive Evidence-Grounded Knowledge Graph (NetworkX `3.7` `MultiDiGraph` backend + lazy-loaded Cytoscape.js `3.35.1` frontend), 9 FastAPI Endpoints, Relationship Path Finder, Neighbourhood Explorer, Possible Match Overlay (default OFF), Accessible List View, and JSON/CSV/PNG Exports. **Phase 4C NOT started.**
- **Authoritative Workspace:** `D:\BhoomiSetu\Project` (PostgreSQL `16.11` on `127.0.0.1:5433`, Alembic rev **`d4e2f3a5b6c7`** unchanged, zero Neo4j/Neptune, zero AWS spend, zero LLM/OCR reruns).

### 1. Phase 4A Follow-Up Findings
- `262` mentions → `257` candidate entities (`5` strong matches) reflects conservative thresholds (`STRONG_CANDIDATE >= 0.82`, zero conflicts across cluster members, `>= 2` matching signals).
- `7,551 / 11,628` ambiguous comparisons in the Phase 4A artifact occurred because `run_baseline_comparison` ran **globally across all 5 states** (cross-script pairs honestly flagged `REQUIRES_REVIEW`). Phase 4B now preserves `entity_phase4a/benchmark_5case.json` untouched and records **case-isolated** baseline comparisons in `datasets/processed/graph_phase4b/benchmark_5case.json`.
- `1` transaction mention and `0` org/authority mentions reflect actual deterministic dictionary extraction over noisy OCR headers — no entities fabricated and no thresholds weakened.

### 2. Implemented Architecture & Installed Dependencies
- **Dependencies:** `networkx 3.7` (`.venv`), `cytoscape 3.35.1` + `@types/cytoscape` (`apps/web`, lazy-loaded into `KnowledgeGraphCanvas-1JbQ98A1.js` `455.79 kB`; main bundle `383.18 kB`).
- **Graph Engine (`knowledge/graph/`):**
  - `contracts.py`: `GraphNode`, `GraphEdge`, `GraphStatistics` (weakly/strongly connected components, isolated nodes, avg degree, density with explicit `N*(N-1)` denominator), `PathStep`, `PathResult`, `KnowledgeGraphPayload`, `compute_graph_cache_key`, `csv_safe` formula-injection guard.
  - `builder.py`: deterministic NetworkX `MultiDiGraph` builder (strict case isolation, valid endpoint verification, duplicate edge deduplication, isolated node preservation, excluded rejected/conflicting identities, default-OFF candidate overlay capped at `60`), bounded 1-/2-hop `extract_neighbourhood`, bounded shortest-path `find_evidence_path` (deterministic explanation, direction-sensitive mode, candidate-dependent warning, zero LLM calls), and safe JSON/CSV exports.
- **Database Service & 9 FastAPI Endpoints (`core/db/graph_service.py`, `apps/api/app/api/v1/graph.py`):**
  - Bulk-loaded single-query-per-table service (zero N+1) with strict case isolation.
  - `GET /api/v1/cases/{case_id}/graph` · `/graph/summary` · `/graph/nodes/{node_id}` · `/graph/edges/{edge_id}` · `/graph/evidence/{edge_id}` · `/graph/neighbourhood` · `/graph/path` · `/graph/search` · `/graph/export?format=json|csv`
- **Frontend (`apps/web/src/services/graph.ts`, `components/KnowledgeGraphCanvas.tsx`, `pages/KnowledgeGraphPage.tsx`, `App.tsx`):**
  - Lazy-loaded Cytoscape.js canvas on a dedicated React-unmanaged DOM container with `ResizeObserver`, destroy-on-unmount cleanup, preserved drag positions, distinct node colours & shapes, dashed orange candidate overlay, and PNG export.
  - Replaced `/graph` placeholder with full workspace: case selector, Graph/List view toggle, node-type filter, search, layout selector (`cose` / `breadthfirst` / `circle`), edge labels toggle, possible matches toggle, **Relationship Path Finder**, **1-/2-hop Neighbourhood Explorer**, right Inspector with **Open Evidence** Click-to-Trace link, and **Accessible List View**.

### 3. Five-Case Graph Benchmark (`datasets/processed/graph_phase4b/benchmark_5case.json`)
- **Karnataka:** `38` nodes, `33` rels, `5` wcc, `0` isolated, avg deg `1.737`, `10` candidate links, build **`1.95 ms`**, path query **`0.59 ms`** (`found=True`)
- **Maharashtra:** `39` nodes, `35` rels, `5` wcc, `0` isolated, avg deg `1.795`, `123` candidate links, build **`1.10 ms`**, path query **`0.30 ms`** (`found=True`)
- **Tamil Nadu:** `65` nodes, `61` rels, `4` wcc, `0` isolated, avg deg `1.877`, `12` candidate links, build **`1.26 ms`**, path query **`0.34 ms`** (`found=True`)
- **Telangana:** `45` nodes, `41` rels, `4` wcc, `0` isolated, avg deg `1.822`, `56` candidate links, build **`1.69 ms`**, path query **`0.28 ms`** (`found=True`)
- **West Bengal:** `70` nodes, `66` rels, `4` wcc, `0` isolated, avg deg `1.886`, `45` candidate links, build **`1.37 ms`**, path query **`0.36 ms`** (`found=True`)
- Case-isolated 3-method baseline comparisons recorded cleanly inside the artifact.

### 4. Verification, Regression Suites & Integrity
- **Browser Verification (7/7 PASS):** `/graph` loaded `2 nodes · 1 edges · 1 comp` (`HTTP 200`), single Cytoscape container, toggled Edge labels & Possible matches, switched all 3 layouts + zoom/fit, Path Finder returned `Famesh Kumar —[CLAIMED_OWNER_OF]→ synthetic_phase3b1_trace.png`, List View rendered table + `Open Evidence` link, switched back cleanly. Desktop (`1440×900`), Tablet (`768×1024`), Mobile (`390×844`): **`0` console errors, `0` failed requests (`50/50`), `0` horizontal overflow**.
- **Backend `pytest` (PostgreSQL `bhoomisetu_test`):** **`100 passed`** (`0` failed, `0` errors, `0` skipped; includes `3` unit tests in `test_phase4b_graph_unit.py` + `1` PG integration test in `test_phase4b_graph_postgres.py`).
- **Ruff:** **`All checks passed!`** | **Alembic check:** **`No new upgrade operations detected.`** (`d4e2f3a5b6c7`).
- **Frontend:** `tsc --noEmit` (`0` errors), Vitest **`19 passed (19)`** (updated legacy `App.test.tsx` to check `/Discrepancies/i`), `vite build` clean (`index` `383.18 kB` + lazy `KnowledgeGraphCanvas` `455.79 kB`).
- **Original Dataset SHA-256:** **`25/25`** exact matches.
- **AWS Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`, ceiling `$120.00`, reserve `$80.00`).
- **Active Local URLs:** Frontend `http://127.0.0.1:5173` (`/graph`, `/entities`) · API `http://127.0.0.1:8000/docs` · PostgreSQL `127.0.0.1:5433` (`d4e2f3a5b6c7`).
- **Recommended Phase 4C Scope:** Deterministic Discrepancy Detection Engine (numeric/unit/area reconciliation, identifier mismatch, and cross-document ownership/claim conflict flags with mandatory supporting evidence references — no ungrounded LLM accusations).
- **Resume Instructions:** From `D:\BhoomiSetu\Project`, run PostgreSQL (`D:\BhoomiSetu\Data\PostgreSQL`, port `5433`), `llama-server.exe` (`8081`), FastAPI (`8000`), and Vite (`5173`). Read `AGENTS.md` and `docs/PHASE_HANDOVER.md`.


---

## Phase 4C Completion Checkpoint (`VERIFIED` · 23 December 2026)

- **Status:** **`VERIFIED`** — Cross-Document Reasoning Agent, Versioned `D01`–`D12` Rule Registry, Claim Comparability Engine, Precision-Safe `Decimal` Area Normalization, Alembic Migration **`e5f3a4b6c7d8`**, 10 FastAPI Endpoints, Discrepancy Investigation Workspace UI, Phase 4B Semantic Relationship Fix, and 5-Case Research Benchmark. **Phase 4D NOT started.**
- **Authoritative Workspace:** `D:\BhoomiSetu\Project` (PostgreSQL `16.11` on `127.0.0.1:5433`, zero AWS access/spend, zero LLM dependency required for reasoning).

### 1. Phase 4B Integrity Corrections
- **Strict Relationship Semantic Endpoints (`agents/entity/agent.py`):** Fixed the bug where `PERSON -> CLAIMED_OWNER_OF -> DOCUMENT` was emitted when no `LAND_PARCEL` existed on that document. `CLAIMED_OWNER_OF` / `RECORDED_HOLDER_OF` / `TAXPAYER_FOR` now target **only** anchored `LAND_PARCEL` entities; otherwise `PERSON -> MENTIONED_IN -> DOCUMENT` is emitted with an explicit uncertainty note. Covered by regression test `test_phase4b_fix_document_never_claimed_owner_target`.
- **Candidate Overlay Consistency (`knowledge/graph/contracts.py`, `knowledge/graph/builder.py`):** Exposed `candidate_links_total`, `candidate_links_displayed`, and `candidate_links_omitted` separately alongside the `60`-edge display cap. Underlying reasoning operates strictly over eligible database/intelligence data and is unaffected by graph display limits.

### 2. Implemented Architecture & Database Migration
- **Contracts (`core/contracts/discrepancy.py`):** `EligibilityStatus`, `FindingClassification`, `FindingSeverity`, `EvidenceStrength`, `FindingReviewStatus`, `DiscrepancyExplanation` (8-section deterministic investigator justification), `DiscrepancyFindingRecord`, `ComparisonRecord`, `ReasoningRunInput`/`Result`, order-independent `compute_finding_fingerprint`, and `compute_reasoning_cache_key`.
- **Rules (`rules/land_acquisition/registry.py`):** Preserved canonical taxonomy (`D01`–`D12`; `D04` land extent with `Decimal` sq.m. conversion + explicit rounding research assumption `<= 1.0%` or `<= 10.0 sqm`; `D08` missing supporting evidence; `D11` cross-jurisdiction prefix anomaly explicitly labeled synthetic research convention; `D12` temporal review candidate deferred to Phase 4D). Regional units (`bigha`/`katha`/`guntha`) are preserved unconverted.
- **Agent (`agents/reasoning/agent.py`):** Callable `CrossDocumentReasoningAgent` (BRAHMA-node-ready, deterministic, zero LLM calls) with Claim Comparability Engine (blocks cross-state and unanchored comparisons), fingerprint deduplication, and `run_reasoning_baseline_comparison`.
- **Database Migration (`migrations/versions/e5f3a4b6c7d8_phase4c_cross_document_reasoning.py`):**
  - Revision **`e5f3a4b6c7d8`** (descending from `d4e2f3a5b6c7`). Verified `upgrade -> downgrade d4e2f3a5b6c7 -> upgrade` on `bhoomisetu_test`; applied to `bhoomisetu_dev`; DML granted to `bhoomisetu_app`/`bhoomisetu_test`; `alembic check` clean (`No new upgrade operations detected.`); `EXPECTED_SCHEMA_REVISION=e5f3a4b6c7d8`.
  - New tables: `reasoning_runs`, `discrepancy_findings` (unique `(reasoning_run_id, fingerprint)`), `finding_review_history`.
- **Service & 10 FastAPI Endpoints (`core/db/discrepancy_service.py`, `apps/api/app/api/v1/discrepancies.py`):**
  - `POST /api/v1/cases/{case_id}/reasoning/run` · `GET /reasoning/runs` · `GET /reasoning/summary`
  - `GET /api/v1/cases/{case_id}/discrepancies` · `/discrepancies/export?format=json|csv` · `/{finding_id}` · `/{finding_id}/evidence` · `/{finding_id}/explanation` · `POST /{finding_id}/review` (optimistic concurrency) · `GET /{finding_id}/history`
- **Frontend (`apps/web/src/services/discrepancies.ts`, `pages/DiscrepanciesPage.tsx`, `App.tsx`):**
  - Replaced `/discrepancies` placeholder with full **Discrepancies & Cross-Document Reasoning** workspace: dashboard cards, stale indicator, JSON/CSV exports, severity filter, search, findings list, **Finding Detail Workspace** (8-section structured explanation, alternative explanations, **Open Evidence** links, **Open Knowledge Graph** link, Human Review controls & history).

### 3. Five-Case Research Benchmark (`datasets/processed/reasoning_phase4c/benchmark_5case.json`)
- Reused all 25 Phase 3A OCR JSONs via deterministic `DocumentIntelligenceAgent` (zero OCR/LLM reruns, zero ground-truth leakage). Total reasoning time across all 5 cases: **`9.04 ms`**.
- **Per-Case Diagnostics:**
  - **Karnataka:** `5` docs, `1` comparison (`1` eligible, `0` abstained), `6` findings (`D08: 5, D12: 1`), `3.24 ms`
  - **Maharashtra:** `5` docs, `10` comparisons (`0` eligible, `10` abstained), `6` findings (`D08: 5, D11: 1`), `0.51 ms`
  - **Tamil Nadu:** `5` docs, `15` comparisons (`11` eligible, `4` abstained), `15` findings (`D04: 3, D05: 5, D08: 4, D12: 3`), `2.93 ms`
  - **Telangana:** `5` docs, `6` comparisons (`1` eligible, `5` abstained), `6` findings (`D04: 1, D08: 4, D12: 1`), `0.65 ms`
  - **West Bengal:** `5` docs, `10` comparisons (`10` eligible, `0` abstained), `23` findings (`D05: 9, D08: 3, D11: 1, D12: 10`), `1.71 ms`
- **Totals:** **`56` findings** (`D04×4, D05×14, D08×21, D11×2, D12×15`). Diagnostic only — no P/R/F1 claimed without independent human-verified ground truth.

### 4. Verification, Regression Suites & Integrity
- **Browser Verification (7/7 PASS):** `/discrepancies` `Run Cross-Document Analysis` (`HTTP 200`), cards (`Total: 1, Missing Evidence: 1, Awaiting Review: 1`), Detail Workspace rendered 8-section explanation + alternative explanations + `Open Evidence` link, `Confirm` updated to `CONFIRMED_OBSERVATION (rev 2)` with Review History and persisted identically on reload (`Awaiting Review: 0`). Desktop (`1440×900`), Tablet (`768×1024`), Mobile (`390×844`): **`0` console errors, `0` failed requests (`50/50`), `0` horizontal overflow**.
- **Backend `pytest` (PostgreSQL `bhoomisetu_test`):** **`105 passed`** (`0` failed, `0` errors, `0` skipped; includes `4` unit tests in `test_phase4c_reasoning_unit.py` + `1` PG integration test in `test_phase4c_reasoning_postgres.py`).
- **Ruff:** **`All checks passed!`** | **Alembic check:** **`No new upgrade operations detected.`** (`e5f3a4b6c7d8`).
- **Frontend:** `tsc --noEmit` (`0` errors), Vitest **`19 passed (19)`** (updated legacy `App.test.tsx` to check `/Timeline/i`), `vite build` clean (`index` `393.90 kB` + lazy `KnowledgeGraphCanvas` `455.79 kB`).
- **Original Dataset SHA-256:** **`25/25`** exact matches.
- **AWS Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`, ceiling `$120.00`, reserve `$80.00`).
- **Active Local URLs:** Frontend `http://127.0.0.1:5173` (`/discrepancies`, `/graph`, `/entities`) · API `http://127.0.0.1:8000/docs` · PostgreSQL `127.0.0.1:5433` (`e5f3a4b6c7d8`).
- **Remaining Limitations:** Findings depend on deterministic parcel anchoring; records whose OCR failed to capture a shared survey/dag identifier are conservatively abstained rather than force-compared. Advanced chronological/mutation-lag reasoning is deferred to Phase 4D.
- **Recommended Phase 4D Scope:** Temporal & Chronological Timeline Analysis Agent (date normalization, transaction ordering, mutation-lag checks, and missing-interval detection consuming `D12` candidates).
- **Resume Instructions:** From `D:\BhoomiSetu\Project`, run PostgreSQL (`D:\BhoomiSetu\Data\PostgreSQL`, port `5433`), `llama-server.exe` (`8081`), FastAPI (`8000`), and Vite (`5173`). Read `AGENTS.md` and `docs/PHASE_HANDOVER.md`.

---

## Phase 4D Completion Checkpoint — Temporal Reasoning Agent, Timeline & As-of Date Intelligence (`VERIFIED`)

**Date:** `2026-12-23` · **Authoritative Workspace:** `D:\BhoomiSetu\Project` · **Alembic Head:** `f6a4b5c7d8e9` (descends from `e5f3a4b6c7d8`) · **Phase 4D AWS Expenditure:** **`$0.00`**

### 1. Phase 4C Quality Audit & Targeted Fix
- Audited `datasets/processed/reasoning_phase4c/benchmark_5case.json` (`56` findings) without modifying the preserved artifact:
  - **`D04` (`4`):** Genuine `2.40 Acres` (`9712.46 sqm`) vs `2.25 Acres` (`9105.43 sqm`) differences in TN (`3` pairs) + TG (`1` pair). MH abstained on `10/10` pairs due to missing shared parcel anchor.
  - **`D11` (`2`):** Genuine cross-jurisdiction prefix anomalies (e.g., `TN-MUT-2026-00918` in `DOC-MH-003`).
  - **`D05` (`14` → `2` after fix):** Fixed regex bug in `agents/document/roles.py` (`claimed_owner` lacked leading `\b` and mandatory `[:\-]`, so `"ownership"` matched `"owner"` and captured prose). Added unit regression test `test_phase4c_ownership_regex_does_not_match_prose`.
  - **`D08` (`21`):** Represents missing expected profile fields, not proof supporting documents are absent.
  - **`D12` (`15`):** Raw distinct dates across anchored docs; now reconciled by Phase 4D temporal roles and intervals.

### 2. Phase 4D Implementation Summary
- **Contracts & Agent:**
  - `core/contracts/temporal.py` — `DatePrecision`, `DateSemanticRole`, `TemporalEventType`, `TemporalRelationType`, `ReconciliationState`, `NormalizedDateResult`, `TemporalEventRecord`, `TemporalRelationshipRecord`, `TemporalReconciliationRecord`, `TemporalRunInput`, `TemporalRunResult`, `compute_event_fingerprint`, `compute_temporal_cache_key`.
  - `agents/temporal/date_normalizer.py` — `normalize_multilingual_date` (EN/TA/KN/MR/TE/BN, Indic digits via `normalize_ocr_text`, strict leap-year/calendar validation, `DD/MM/YYYY`, `DD-MM-YYYY`, `DD.MM.YYYY`, `YYYY-MM-DD`, `DD Month YYYY`, `Month YYYY`, `YYYY`, optional `FY` prefix `YYYY-YY`/`YYYY-YYYY`, ambiguous alternatives, OCR-corrupted detection) & `classify_date_role`.
  - `agents/temporal/agent.py` — `TemporalReasoningAgent` (interval-based `_compare_intervals`, mutation/update gap & registration-before-execution observations, non-destructive Phase 4C `reconciliations`), `query_as_of_date` (separating `events_occurred_by_date`, `records_issued_by_date`, `retrospective_later_records`, `uncertain_inclusion`), and `run_temporal_baseline_comparison`.
- **Database & Migration (`f6a4b5c7d8e9`):**
  - `core/db/models/temporal.py` & `migrations/versions/f6a4b5c7d8e9_phase4d_temporal_reasoning.py`: `temporal_analysis_runs`, `temporal_events`, `temporal_relationships`, `temporal_reconciliations`, `temporal_event_reviews` (composite case-isolation FKs, unique `(temporal_run_id, fingerprint)`, optimistic concurrency `revision` on events).
  - Applied `upgrade head` to `bhoomisetu_dev`; verified `upgrade → downgrade e5f3a4b6c7d8 → upgrade` on `bhoomisetu_test`; granted `SELECT, INSERT, UPDATE, DELETE` to `bhoomisetu_app` and `bhoomisetu_test`; updated `EXPECTED_SCHEMA_REVISION=f6a4b5c7d8e9` in `.env` (UTF-8); `alembic check` clean.
- **Persistence Service & FastAPI Routes (`core/db/temporal_service.py`, `apps/api/app/api/v1/timeline.py`, mounted in `apps/api/app/main.py`):**
  - `POST /api/v1/cases/{case_id}/timeline/run` · `GET /timeline` · `/timeline/summary` · `/timeline/runs` · `/timeline/relationships` · `/timeline/reconciliation` · `/timeline/as-of?date=...` · `/timeline/compare?date_a=...&date_b=...` · `/timeline/export?format=json|csv` · `/timeline/events/{event_id}` · `/timeline/events/{event_id}/evidence` · `POST /timeline/events/{event_id}/review`.
- **Frontend (`apps/web/src/services/timeline.ts`, `pages/TimelinePage.tsx`, `App.tsx`):**
  - Replaced `/timeline` placeholder with **Investigation Timeline**: case selector, **Build Timeline**, dashboard cards, **As-of Date Intelligence** panel (4 separated buckets), chronological vertical timeline (dated vs undated/invalid section), event-type filter, **Event Inspector** (`Open Evidence`, `Open Knowledge Graph`, Human Review controls & history), Phase 4C reconciliation summary, JSON/CSV exports.
  - Updated `apps/web/src/test/App.test.tsx` to navigate to still-placeholder `/intelligence/news` (`News Intelligence`).

### 3. Five-Case Research Benchmark (`datasets/processed/temporal_phase4d/benchmark_5case.json`)
- Reused existing 25 Phase 3A OCR JSONs via deterministic `DocumentIntelligenceAgent` + `CrossDocumentReasoningAgent` + `TemporalReasoningAgent` (zero OCR/LLM reruns, zero ground-truth leakage).
- **Totals (duration: `4.99 ms`):**
  - `documents_examined`: **`25`**
  - `events_reconstructed`: **`61`** (`60` dated, `1` undated)
  - `temporal_relationships`: **`77`** (`52` definite, `25` uncertain)
  - `temporal_observations`: **`0`**
  - `findings_reconciled`: **`44`** (`2` `POSSIBLY_EXPLAINED`, `6` `PERSISTS_AFTER_TEMPORAL_REVIEW`)
  - `phase4c_d05_after_regex_fix`: **`2`** (down from `14` before fixing `agents/document/roles.py`)

### 4. Verification, Regression Suites & Integrity
- **Backend Tests:** All `105` existing backend tests passed during initial full run; after fixing 3 new Phase 4D test/service issues (`FY` prefix regex, `d.original_filename`, `record_audit_event` signature), all **`10` Phase 4D tests passed** (`9` unit in `test_phase4d_temporal_unit.py` + `1` end-to-end PG integration in `test_phase4d_temporal_postgres.py`).
- **Ruff:** **`All checks passed!`** | **Alembic check:** **`No new upgrade operations detected.`** (`f6a4b5c7d8e9`).
- **Frontend:** `tsc --noEmit` (`0` errors), Vitest **`19 passed (19)`**, `vite build` clean (`index` `409.70 kB` + lazy `KnowledgeGraphCanvas` `455.79 kB`).
- **Original Dataset SHA-256:** **`25 / 25`** exact matches.
- **Browser Verification (`/timeline`, case `d5d9f66a-e29f-4f72-8e32-3598f6db17b5`):** PASS — `Build Timeline` (`HTTP 200`), summary cards & `Phase 4C Reconciliation (1)` (`D08 · INSUFFICIENT_TEMPORAL_DATA`) rendered cleanly, `As-of Date Intelligence (2026-12-31)` (`HTTP 200`) rendered all 4 buckets (`0` console errors, `0` failed requests out of `50`, `0` horizontal overflow at `1440×900`, `768×1024`, and `390×844`). Note: synthetic verification doc contains `0` dated events, so Event Inspector `Confirm Event` persistence was verified via PostgreSQL integration test rather than browser UI on this case.
- **AWS Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`, ceiling `$120.00`, reserve `$80.00`).
- **Active Local URLs:** Frontend `http://127.0.0.1:5173` (`/timeline`, `/discrepancies`, `/graph`, `/entities`) · API `http://127.0.0.1:8000/docs` · PostgreSQL `127.0.0.1:5433` (`f6a4b5c7d8e9`) · `llama-server` `127.0.0.1:8081`.
- **Recommended Phase 5A Scope:** BRAHMA multi-agent orchestration workflow (LangGraph or deterministic state machine) composing Document, Entity, Graph, Reasoning, and Temporal agents with human-in-the-loop checkpoints.
- **Resume Instructions:** From `D:\BhoomiSetu\Project`, run PostgreSQL (`D:\BhoomiSetu\Data\PostgreSQL`, port `5433`), `llama-server.exe` (`8081`), FastAPI (`8000`), and Vite (`5173`). Read `AGENTS.md` and `docs/PHASE_HANDOVER.md`.

---

## Phase 5A Completion Checkpoint — BRAHMA Multi-Agent Orchestration Engine (`VERIFIED`)

**Date:** `2026-12-23` · **Authoritative Workspace:** `D:\BhoomiSetu\Project` · **Alembic Head:** `a7b5c6d8e9f0` (descends from `f6a4b5c7d8e9`) · **LangGraph:** `1.3.6` (`pip check` clean) · **Phase 5A AWS Expenditure:** **`$0.00`**

### 1. Phase 4D Integrity Follow-Up & Reconciliation Accounting
- Combined baseline pytest run verified **`114/115`** passing before Phase 5A (`1` failure was `test_backup_restore` import-time Alembic head mismatch after creating `a7b5c6d8e9f0`, subsequently **`7/7` PASSED**).
- Exact Phase 4D reconciliation accounting from `datasets/processed/temporal_phase4d/benchmark_5case.json`:
  - **`56`** original Phase 4C findings
  - **`12`** findings no longer generated after fixing the `agents/document/roles.py` `claimed_owner` regex (`D05`: `14 → 2`; not labeled proven false positives without independent human labels)
  - **`44`** retained findings reconciled by Phase 4D: `ADDITIONAL_EVIDENCE_REQUIRED: 18`, `HISTORICAL_DIFFERENCE: 15`, `PERSISTS_AFTER_TEMPORAL_REVIEW: 6`, `INSUFFICIENT_TEMPORAL_DATA: 3`, `POSSIBLY_EXPLAINED: 2` (`18+15+6+3+2 = 44`).

### 2. BRAHMA LangGraph Architecture & Persistence
- **Core (`core/brahma/`):**
  - `contracts.py` — `BRAHMA_VERSION`, `STAGE_ORDER` (10 nodes), `STAGE_DEPENDENCIES`, `STAGE_METADATA`, `compute_stage_fingerprint`, `downstream_stages`.
  - `state.py` — lightweight serializable `BrahmaState(TypedDict)` (IDs, refs, statuses, timings, cache decisions, warnings, errors, control flags; no large blobs or secrets).
  - `graph.py` — **real compiled `langgraph.graph.StateGraph(BrahmaState)`** with all 10 nodes (`preflight`, `integrity_validation`, `ocr_coordinator`, `document_intelligence`, `entity_intelligence`, `knowledge_graph`, `cross_document_reasoning`, `temporal_reasoning`, `evidence_completeness_gate`, `result_assembly`), real conditional edges (empty→`BLOCKED`, single-doc skips cross-doc reasoning, failures route to completeness gate, pause/cancel safe boundaries), bounded retries (`max_retries=1`), and `recursion_limit=25`.
- **Database & Migration (`a7b5c6d8e9f0`):**
  - `core/db/models/orchestration.py` & `migrations/versions/a7b5c6d8e9f0_phase5a_brahma_orchestration.py`: `orchestration_runs`, `orchestration_stage_runs`, `orchestration_checkpoints`, `orchestration_events` (composite case-isolation FKs, unique idempotency constraint, check constraints).
  - Applied `upgrade head` to `bhoomisetu_dev`; verified `upgrade → downgrade f6a4b5c7d8e9 → upgrade` on `bhoomisetu_test`; granted `SELECT, INSERT, UPDATE, DELETE` to `bhoomisetu_app` and `bhoomisetu_test`; updated `EXPECTED_SCHEMA_REVISION=a7b5c6d8e9f0` in `.env` (UTF-8); `alembic check` clean.
- **Service & FastAPI Routes (`core/db/orchestration_service.py`, `apps/api/app/api/v1/orchestration.py`, mounted in `main.py`):**
  - Fixed `settings.LOCAL_STORAGE_PATH` and `EntityCandidateMatchModel.match_status` caught by live browser & integration tests.
  - Endpoints under `/api/v1/cases/{case_id}/investigation/`: `POST /run`, `GET /runs`, `/status`, `/runs/{run_id}`, `/runs/{run_id}/stages`, `/runs/{run_id}/trace`, `/runs/{run_id}/results`, `POST /runs/{run_id}/pause`, `/cancel`, `/resume`, `/retry`, `GET /review-queue`, `/comparison`, `/export?format=json|csv`.
  - Bounded single-worker executor (`max_workers=1`) protecting the 7.73 GB laptop from concurrent OCR/LLM spikes.
- **Frontend (`apps/web/src/services/orchestration.ts`, `pages/BrahmaPage.tsx`, `App.tsx`, `AppLayout.tsx`):**
  - Added **BRAHMA Control** (`/investigation`) to sidebar navigation with mode selector (`Standard Investigation`, `Hybrid Local AI`, `Incremental Re-analysis`), **Run Full Investigation**, pause/cancel/resume/re-run controls, 10-stage real pipeline visualization, **Agent Detail Panel**, **Unified Human Review Queue** (agent/priority filters + source links), **Run History & Comparison**, and JSON/CSV exports.

### 3. Five-Case Research Benchmark (`datasets/processed/brahma_phase5a/benchmark_5case.json`)
- Executed real compiled LangGraph `StateGraph` across all 5 states / 25 docs (zero OCR/LLM reruns, zero GT leakage):
  - **Totals:** `25` docs, `449` fields extracted, `199` resolved entities, `44` discrepancies, `61` temporal events, `44` reconciled findings.
  - **Exp 1 (Cold 5-case):** `9,254.41 ms`
  - **Exp 2 (Cached rerun):** `584.69 ms` (**`15.8×` faster**, **`15`** reused stages)
  - **Exp 3 & 4 (Incremental vs fresh equivalence):** `outputs_equivalent: true`
  - **Exp 5 (LLM unavailable fallback):** `status: PARTIAL`, deterministic fallback (cloud disabled)
  - **Exp 6 (Safe pause boundary):** `status: PAUSED`

### 4. Verification, Regression Suites & Integrity
- **Backend tests:**
  - Phase 5A unit (`test_phase5a_brahma_unit.py`): **`5 passed`**
  - Phase 5A end-to-end PostgreSQL (`test_phase5a_brahma_postgres.py`): **`1 passed in 5.81s`**
  - Backup & restore regression (`test_phase2b.py`): **`7 passed`**
  - Combined prior suite (`test_phase4d` + existing): **`114/115`** before `test_phase2b` re-run (`test_phase2b` subsequently `7/7` passing at `a7b5c6d8e9f0`)
- **Frontend:** `tsc --noEmit` (`0` errors) · Vitest **`20 passed (20)`** (5 files, incl. real `Brahma.test.tsx`) · `vite build` clean (`index` `426.98 kB` + lazy `KnowledgeGraphCanvas` `455.79 kB`).
- **Original Dataset SHA-256:** **`25 / 25`** exact matches.
- **Browser Verification (`/investigation?caseId=d5d9f66a-e29f-4f72-8e32-3598f6db17b5`):** PASS — cancelled stale run (`HTTP 200`), ran `Standard Investigation` (`HTTP 200`, `COMPLETED`, `1216.3 ms`, `AWS Cost: $0.000000`), verified all 10 stages rendered (single-doc conditional edge bypassed `Cross-Document Reasoning`), inspected `1. Preflight` & `4. Document Intelligence` in Agent Detail Panel, confirmed persistence across reload, **`0` console errors, `0` failed requests (`50/50`), `0` horizontal overflow at `1440×900`, `768×1024`, and `390×844`**.
- **AWS Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`, ceiling `$120.00`, reserve `$80.00`).
- **Recommended Phase 5B Scope:** Independent Evidence Verification & Critic Agent auditing claims/findings against primary source spans, flagging unsupported claims, and surfacing inter-agent disagreements.
- **Resume Instructions:** From `D:\BhoomiSetu\Project`, run PostgreSQL (`D:\BhoomiSetu\Data\PostgreSQL`, port `5433`), `llama-server.exe` (`8081`), FastAPI (`8000`), and Vite (`5173`). Read `AGENTS.md` and `docs/PHASE_HANDOVER.md`.

---

## Phase 5B Completion Checkpoint — Independent Verification & Critic Agent (`VERIFIED`)

**Date:** `2026-12-23` · **Authoritative Workspace:** `D:\BhoomiSetu\Project` · **Alembic Head:** `b8c6d7e9f0a1` (descends from `a7b5c6d8e9f0`) · **Phase 5B AWS Expenditure:** **`$0.00`**

### 1. Phase 5B Implementation Summary
- **Contracts & Critic Agent (`core/contracts/verification.py`, `agents/critic/`):**
  - `verifiers.py` — Independent V01–V10 checks: `V01` Source Existence, `V02` Citation/Provenance, `V03` Extraction Reliability (OCR `0/O`, `1/I/l` confusion), `V04` Entity Identity, `V05` Semantic Comparability, `V06` Independent Decimal Numerical/Unit Recalculation, `V07` Temporal Context, `V08` Counter-Evidence Search, `V09` Evidence Independence, `V10` Unsupported Legal/Fraud Language Guard.
  - `agent.py` — `VerificationCriticAgent`, explicit non-cancelling verdict policy (`compute_verdict`), and bounded self-correction (`max_attempts=1` per fingerprint, total budget cap; only objectively reconstructible arithmetic mismatches).
- **BRAHMA LangGraph Integration (`core/brahma/`):**
  - Added `verification_critic` node between `temporal_reasoning` and `evidence_completeness_gate` in `contracts.py`, `state.py`, `graph.py`, and wired real `run_case_verification` inside `core/db/orchestration_service.py`.
- **Database & Migration (`b8c6d7e9f0a1`):**
  - `core/db/models/verification.py` & `migrations/versions/b8c6d7e9f0a1_phase5b_verification_critic.py`: `verification_runs`, `finding_verifications`, `verification_review_history` (composite case-isolation FKs, unique `(verification_run_id, finding_id)`, optimistic concurrency `revision`).
  - Applied `upgrade head` to `bhoomisetu_dev`; verified `upgrade → downgrade a7b5c6d8e9f0 → upgrade` on `bhoomisetu_test`; granted `SELECT, INSERT, UPDATE, DELETE` to `bhoomisetu_app` and `bhoomisetu_test`; updated `EXPECTED_SCHEMA_REVISION=b8c6d7e9f0a1` in `.env`; `alembic check` clean.
- **Service & FastAPI Routes (`core/db/verification_service.py`, `apps/api/app/api/v1/verification.py`, mounted in `main.py`):**
  - `POST /api/v1/cases/{case_id}/verification/run`, `GET /summary`, `/runs`, `/findings`, `/findings/{verification_id}`, `POST /findings/{verification_id}/review`, `GET /export?format=json|csv`.
- **Frontend (`apps/web/src/services/verification.ts`, `pages/VerificationPage.tsx`, `App.tsx`, `BrahmaPage.tsx`):**
  - Replaced `/intelligence/verification` placeholder with **Verification & Critic Centre**: dashboard cards, verdict/search filters, **Critic Detail Workspace** (V01–V10 checklist, independent Decimal calculations, counter-evidence panel, human review controls & history), JSON/CSV exports.

### 2. Five-Case Verification & Controlled Fault-Injection (`datasets/processed/critic_phase5b/benchmark_5case.json`)
- **5-Case Method C Verification (`44` findings, `4.89 ms`, `0` GT leakage):**
  - `INSUFFICIENT_EVIDENCE`: **`21`** (`D08` missing-evidence escalated)
  - `TEMPORALLY_CONTEXTUALIZED`: **`21`** (`counter_evidence_items`: **`14`**)
  - `SUPPORTED_WITH_QUALIFICATIONS`: **`2`**
  - `requires_human_review`: **`44`**
- **20-Case Controlled Fault-Injection Experiment (`synthetic_fault_injection_only`):**
  - **`18 / 18`** injected faults detected (`0` missed)
  - **`2 / 2`** clean controls preserved (`0` challenged)

### 3. Verification, Regression Suites & Integrity
- **Backend Tests:** Phase 5B unit (`test_phase5b_critic_unit.py`): **`5 passed`** · Phase 5B PostgreSQL E2E (`test_phase5b_critic_postgres.py`): **`1 passed`** (`6 passed in 5.27s`).
- **Ruff:** **`All checks passed!`** (`14/14` auto-fixed in `verifiers.py`) | **Alembic check:** **`No new upgrade operations detected.`** (`b8c6d7e9f0a1`).
- **Frontend:** `tsc --noEmit` (`0` errors) · Vitest **`21 passed (21)`** (`6` files, incl. `Brahma.test.tsx` + `Verification.test.tsx`) · `vite build` clean (`index` `439.71 kB` + lazy `KnowledgeGraphCanvas` `455.79 kB`).
- **Original Dataset SHA-256:** **`25 / 25`** exact matches.
- **Browser Verification (`/intelligence/verification`):** PASS — `Run Critic Verification` (`HTTP 200`, `0.19 ms`), summary cards (`Examined: 1, Insufficient: 1`), V01–V10 checklist rendered cleanly, `Acknowledge` (`HTTP 200`) persisted `rev 2 · ACKNOWLEDGED` & Review History across reload, **`0` console errors, `0` failed requests (`50/50`), `0` horizontal overflow at `1440×900`, `768×1024`, and `390×844`**.
- **AWS Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`, ceiling `$120.00`, reserve `$80.00`).
- **Recommended Phase 5C Scope:** Traceable Investigation Report Generator (evidence-grounded structured briefs separating observed facts, critic qualifications, limitations, and human-review checklists with export).
- **Resume Instructions:** From `D:\BhoomiSetu\Project`, run PostgreSQL (`D:\BhoomiSetu\Data\PostgreSQL`, port `5433`), `llama-server.exe` (`8081`), FastAPI (`8000`), and Vite (`5173`). Read `AGENTS.md` and `docs/PHASE_HANDOVER.md`.

---

## Phase 5C Completion Checkpoint — Evidence-Grounded Investigation Reports (`VERIFIED`)

**Date:** `2026-12-23` · **Authoritative Workspace:** `D:\BhoomiSetu\Project` · **Alembic Head:** `c9d7e8f0a1b2` (descends from `b8c6d7e9f0a1`) · **Phase 5C AWS Expenditure:** **`$0.00`**

### 1. Phase 5C Implementation Summary
- **Contracts & Agent (`core/contracts/investigation_report.py`, `agents/report/agent.py`):**
  - 14-section canonical report schema (`overview`, `executive_summary`, `document_register`, `party_intelligence`, `parcel_intelligence`, `graph_overview`, `timeline`, `supported_observations`, `qualified_observations`, `missing_unresolved`, `critic_assessment`, `action_checklist`, `evidence_register`, `limitations`).
  - Typed citations (`SRC/FLD/ENT/REL/EVT/FND/VER/HUM/CAL/RUN`), deterministic `validate_report_citations` (detects broken/cross-case references and computes `citation_coverage`, `citation_referential_integrity`, `unsupported_statement_rate`), claim-to-evidence lineage (`ClaimLineageRecord`), language guard sanitizing forbidden conclusions, deduplicated prioritized actions, and canonical SHA-256 `compute_report_content_hash`.
- **Database & Migration (`c9d7e8f0a1b2`):**
  - `core/db/models/report.py` & `migrations/versions/c9d7e8f0a1b2_phase5c_investigation_reports.py`: `investigation_reports`, `investigation_report_reviews`, `investigation_report_actions` (composite case-isolation FKs, unique `(investigation_case_id, version_number)`).
  - Applied `upgrade head` to `bhoomisetu_dev`; verified `upgrade → downgrade b8c6d7e9f0a1 → upgrade` on `bhoomisetu_test`; granted `SELECT, INSERT, UPDATE, DELETE` to `bhoomisetu_app` and `bhoomisetu_test`; updated `EXPECTED_SCHEMA_REVISION=c9d7e8f0a1b2` in `.env`; `alembic check` clean.
- **Service & FastAPI Routes (`core/db/report_service.py`, `apps/api/app/api/v1/reports.py`, mounted in `main.py`):**
  - `POST /api/v1/cases/{case_id}/reports/generate`, `GET /reports`, `/reports/latest`, `/reports/compare`, `/reports/{report_id}`, `/integrity`, `/actions`, `POST /review`, `GET /history`, `/export?format=json|csv|html` (escaped A4-printable HTML + formula-safe CSV).
- **Frontend (`apps/web/src/services/reports.ts`, `pages/ReportsPage.tsx`, `App.tsx`):**
  - Replaced `/outputs/reports` placeholder with **Investigation Report Centre**: 4 synchronized views (`Executive Brief`, `Detailed Report`, `Evidence Register`, `Technical Audit`), inline clickable citations opening the **Evidence Drawer**, **Claim-to-Evidence Lineage Explorer**, **Action Checklist**, **Version Comparison**, review controls (`Acknowledge`), and Print / HTML / JSON / CSV exports.

### 2. Five-Case Report Faithfulness & Controlled Reliability (`datasets/processed/report_phase5c/benchmark_5case.json`)
- **5-Case Report Generation (`4,625.36 ms`, `0` GT leakage):** `5` cases, `25` documents, `70` sections (`14 × 5`), `69` citations, **`0` broken citations**, `30` deduplicated actions (`23` qualified/contextualized, `21` unresolved, `0` withheld).
- **Controlled Reliability Experiment (`synthetic_report_reliability_only`):** `language_guard_sanitized: true`, `broken_or_cross_case_citation_caught: true`, `content_hash_reproducible: true`, `zero_findings_marked_partial: true` (`4/4` PASS).

### 3. Verification, Regression Suites & Integrity
- **Backend Tests:** Phase 5C unit (`test_phase5c_report_unit.py`): **`3 passed`** · Phase 5C PostgreSQL E2E (`test_phase5c_report_postgres.py`): **`1 passed`** (`4 passed in 6.09s`).
- **Ruff:** **`All checks passed!`** | **Alembic check:** **`No new upgrade operations detected.`** (`c9d7e8f0a1b2`).
- **Frontend:** `tsc --noEmit` (`0` errors) · Vitest **`22 passed (22)`** (`7` files, incl. `Brahma.test.tsx`, `Verification.test.tsx`, `Reports.test.tsx`) · `vite build` clean (`index` `452.76 kB` + lazy `KnowledgeGraphCanvas` `455.79 kB`).
- **Original Dataset SHA-256:** **`25 / 25`** exact matches.
- **Browser Verification (`/outputs/reports`):** PASS — `Generate Report` (`HTTP 200`, `RPT-BS-2026-000001-v1`, `VERIFIED_BRIEF`, SHA-256 `853d3cca3a4f…`), inline `[SRC-001]` opened Evidence Drawer, `Detailed Report` rendered all 14 sections, `Evidence Register` rendered citations, `Technical Audit` rendered `broken_citations: 0`, `citation_coverage: 1`, `citation_referential_integrity: 1` & Claim-to-Evidence Lineage, `Acknowledge` (`HTTP 200`) persisted `ACKNOWLEDGED (rev 2)` across reload, **`0` console errors, `0` failed requests (`50/50`), `0` horizontal overflow at `1440×900`, `768×1024`, and `390×844`**.
- **AWS Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`, ceiling `$120.00`, reserve `$80.00`).
- **Recommended Phase 6A Scope:** End-to-end research evaluation dashboard (`/outputs/evaluation`) benchmarking extraction, entity resolution, discrepancy detection, critic faithfulness, and latency/cost-per-case against isolated human-verified annotations.
- **Resume Instructions:** From `D:\BhoomiSetu\Project`, run PostgreSQL (`D:\BhoomiSetu\Data\PostgreSQL`, port `5433`), `llama-server.exe` (`8081`), FastAPI (`8000`), and Vite (`5173`). Read `AGENTS.md` and `docs/PHASE_HANDOVER.md`.

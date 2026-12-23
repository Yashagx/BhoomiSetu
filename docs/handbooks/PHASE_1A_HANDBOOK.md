# BhoomiSetu AI — Phase 1A Technical & Academic Handbook

**Document Version:** `v1.0`  
**Phase Identifier:** `Phase 1A — Local Application Foundation`  
**Completion Date:** `19 December 2026`  
**Project Owner:** Yash Agarwal (`ya1675@srmist.edu.in`), SRM Institute of Science and Technology  
**Cloud Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`; zero AWS resources created)

---

## 1. Phase Overview
Phase 1A establishes the **runnable, tested, local-first application foundation** for BhoomiSetu AI: a FastAPI backend with typed Pydantic Settings, structured JSON logging, request IDs, CORS, uniform error handling, provider-independent interfaces (`LLMProvider`, `OCRProvider`, `StorageProvider`) with deterministic mock/local implementations, a responsive React + TypeScript + Vite + Tailwind frontend, Windows PowerShell automation scripts, local Git initialization (`main`), and automated test suites.

**What Is Intentionally NOT in Phase 1A:** PostgreSQL migrations (Phase 1C), ground-truth labels (Phase 1B), document uploads (Phase 2A), S3/OCR/Bedrock integrations (Phases 2C–3B), Knowledge Graph / BRAHMA / Critic agents (Phases 4A–5C), and GitHub pushing.

## 2. Local Environment Setup (Windows 11)
- **Python:** `3.13.2` with isolated `.venv` (no global package pollution)
- **Node.js / npm:** `v22.20.0` / `9.9.4`
- **Git:** `2.46.0.windows.1` — initialized locally on branch `main` (no remote, no commit, no push)
- **PostgreSQL / Docker / Tesseract:** Not detected locally (`psql` and `tesseract` not in `PATH`, no PostgreSQL Windows service). Phase 1A runs completely without them and reports `database: not_configured` truthfully.
- **Ports Used:** Backend `127.0.0.1:8000` · Frontend `127.0.0.1:5173` (both bound strictly to localhost).

## 3. Implemented Architecture & Directory Structure
```text
BhoomiSetu/
├── apps/
│   ├── api/                 # FastAPI backend, routes, schemas, middleware, tests
│   └── web/                 # React + TS + Vite + Tailwind frontend, SVG brand, tests
├── core/
│   ├── configuration/       # Typed Pydantic Settings + financial guardrail validators
│   ├── contracts/           # Shared LLM, OCR, and Storage Pydantic contracts
│   ├── model_router/        # Provider-independent LLM router (mock default)
│   ├── observability/       # Structured JSON logging + ContextVar request ID
│   └── orchestration/       # Reserved namespace for BRAHMA (Phase 5A)
├── adapters/providers/
│   ├── llm/                 # LLMProvider ABC + deterministic MockLLMProvider
│   ├── ocr/                 # OCRProvider ABC + deterministic MockOCRProvider
│   └── storage/             # StorageProvider ABC + path-traversal-safe LocalStorageProvider
├── scripts/                 # setup.ps1, start-dev.ps1, stop-dev.ps1, test.ps1, verify-environment.ps1
└── tests/unit/              # Core config, router, mock provider & storage security tests
```

## 4. Key Concepts Explained (Student-Friendly)
- **Python Virtual Environment (`.venv`):** An isolated Python folder keeping BhoomiSetu's libraries separate from other projects (such as Banarsi Gathri) and the system Python installation.
- **FastAPI:** A modern Python web framework that automatically validates incoming JSON, generates interactive Swagger docs (`/docs`), and provides fast async request handling.
- **Pydantic & Pydantic Settings:** Strictly typed data contracts that reject invalid inputs or unsafe env flags at startup (for example, refusing `AWS_OUT_OF_POCKET_ALLOWED=true` or `LLM_PROVIDER=bedrock` when `AWS_EXECUTION_ENABLED=false`).
- **React + TypeScript + Vite:** React builds reusable UI components, TypeScript prevents type bugs at compile time, and Vite delivers instant local dev reloads and optimized production bundles.
- **Provider Abstraction:** Core code depends on `LLMProvider`, `OCRProvider`, and `StorageProvider` interfaces instead of AWS SDKs directly — enabling `$0` local mock testing today and seamless Bedrock/Textract/S3 swap-in later.
- **Path-Traversal Protection:** `LocalStorageProvider._safe_path()` rejects `..`, absolute paths, Windows drive letters, backslashes, and symlinks/paths escaping `root_dir`, ensuring untrusted file keys can never read or overwrite arbitrary host files.

## 5. Implemented Backend API Contracts
| Method | Endpoint | Purpose | Example Key Fields |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Root liveness probe | `status: "ok"`, `application`, `version`, `environment` |
| `GET` | `/api/v1/health` | Versioned liveness probe | Same as `/health` |
| `GET` | `/api/v1/ready` | Truthful component readiness | `ready`, `components[]` (`api_server`, `local_storage`, `llm_provider=mock`, `ocr_provider=mock`, `database=not_configured`, `aws_execution=disabled`) |
| `GET` | `/api/v1/system/status` | Live runtime snapshot | `backend`, `aws_execution: false`, `aws_project_budget_usd: 120`, `aws_protected_reserve_usd: 80`, `llm_provider`, `ocr_provider`, `storage_provider`, `database_status`, `request_id` |
| `GET` | `/api/v1/system/capabilities` | Implemented vs. planned matrix | `capabilities[]` with `implemented` / `mock` / `planned` / `deferred` |

**Interactive API Docs:** `http://127.0.0.1:8000/docs` (Swagger UI) & `http://127.0.0.1:8000/redoc`.  
**Error Envelope:** Every `4xx`/`5xx` (including unmatched `404` routes via `StarletteHTTPException` handler) returns `{ error_code, message, request_id, timestamp }` with `X-Request-ID` header.

## 6. Startup, Testing & Shutdown (Windows PowerShell)
```powershell
# Verify tools and ports
.\scripts\verify-environment.ps1

# One-time / idempotent setup
.\scripts\setup.ps1

# Start backend (8000) and frontend (5173) locally
.\scripts\start-dev.ps1

# Run all automated checks (pytest, ruff, typecheck, vitest, build)
.\scripts\test.ps1

# Stop ONLY project-owned processes
.\scripts\stop-dev.ps1
```

## 7. Security & AWS Cost Safeguards
- Cloud execution is disabled by default (`AWS_EXECUTION_ENABLED=false`) and validated by Pydantic Settings.
- `AWS_OUT_OF_POCKET_ALLOWED`, `AWS_PAID_PLAN_ALLOWED`, `AWS_EXTERNAL_PAYMENT_ALLOWED`, and `AWS_AUTOMATIC_PURCHASES_ALLOWED` raise `ValidationError` if set to `True`.
- `DATABASE_URL`, `AWS_PROFILE`, credentials, and secrets are **never** returned by any API endpoint.
- Frontend Settings page is strictly **read-only** — zero browser toggles can enable AWS.
- `.gitignore` verified via `git check-ignore` to exclude `.env`, `.venv/`, `node_modules/`, `.aws/`, `local_storage/`, `Major Project.zip`, and `BS/DATASET/`.

## 8. Research Relevance & Academic Honesty
Phase 1A eliminates "vaporware UI" risk by separating implemented foundation capabilities from planned research features:
- Zero fake case counts, risk percentages, AI accuracy metrics, or placeholder land records appear on the Dashboard.
- Every future route displays an honest `Planned · Phase X` card explaining its intended capability.
- `MockLLMProvider` and `MockOCRProvider` explicitly label outputs `is_mock=True` and never invent document-specific findings or leak ground-truth anomalies.

## 9. Demonstration Guide (Faculty Walkthrough)
1. Run `.\scripts\start-dev.ps1` and open `http://127.0.0.1:5173`.
2. Show the clean **Dashboard** — live `API Online`, `LLM: mock`, `OCR: mock`, `AWS Off`, and honest empty investigation state.
3. Click **System Status** — show live `/api/v1/ready` (`database: not_configured`, `aws_execution: disabled`), `/system/status` (`request_id`), and `/system/capabilities`.
4. Click **Settings** — point out read-only `$120` cap, `$80` reserve, `$0` out-of-pocket, and absence of any frontend AWS toggle.
5. Click **Cases / Knowledge Graph / News** — demonstrate honest `Not Yet Implemented` states.
6. Open `http://127.0.0.1:8000/docs` and execute `GET /api/v1/system/status` live.
7. Run `.\scripts\test.ps1` to show passing `pytest`, `ruff`, `tsc`, `vitest`, and Vite build checks.

## 10. Viva & Technical Interview Q&A (16 Questions)
1. **Why build a virtual environment (`.venv`) instead of installing packages globally?** Isolates dependencies so BhoomiSetu never breaks other Python projects (or system tools) and ensures reproducible builds.
2. **Why does the backend work without PostgreSQL in Phase 1A?** Health, readiness, status, capabilities, and provider contracts are decoupled from the DB; readiness truthfully reports `database: not_configured` until Phase 1C.
3. **Why did you use `StarletteHTTPException` instead of only FastAPI's `HTTPException`?** Starlette internally raises its own `HTTPException` for unmatched 404/405 routes; handling it guarantees uniform JSON error envelopes across every error path.
4. **What does `Annotated[Settings, Depends(get_settings)]` do?** It is FastAPI's modern dependency-injection pattern, cleanly passing typed settings while satisfying strict `ruff` (`B008`) lint rules without suppression.
5. **How do Pydantic Settings protect the `$120` budget policy?** Field bounds and validators raise `ValidationError` at startup if paid/out-of-pocket flags are enabled or if cloud providers are selected with `AWS_EXECUTION_ENABLED=false`.
6. **Why return `X-Request-ID` on every API response?** Correlates browser errors, API responses, and structured JSON server logs for rapid debugging and audit traceability.
7. **How does `LocalStorageProvider` prevent path traversal attacks?** Rejects `..`, leading `/`, backslashes, drive colons, null bytes, and verifies `candidate.resolve().relative_to(root_dir)`.
8. **Why shouldn't mock providers return fake discrepancies from the dataset?** Returning hardcoded expected answers hides unimplemented pipelines and risks contaminating benchmarks or misleading evaluators.
9. **Why avoid WebSockets and continuous polling in Phase 1A?** Unnecessary complexity and network noise for static system status; fetch-on-load plus explicit manual refresh is simpler, cleaner, and easier to debug.
10. **Why is the Settings page read-only?** Safety-critical flags (`AWS_EXECUTION_ENABLED`, spending caps) must never be modifiable from an unauthenticated browser UI or exposed in client bundles.
11. **What does `git check-ignore` verify?** Proves sensitive/heavy paths (`.env`, `.aws/`, `.venv/`, `BS/DATASET/`, `Major Project.zip`) are excluded before any future commit.
12. **Why didn't you push to GitHub yet?** Phase 1A explicitly limits Git to local initialization on `main`; remote creation and commits require separate authorization.
13. **What is the difference between `/health` and `/api/v1/ready`?** `/health` checks whether the HTTP process is alive (liveness); `/api/v1/ready` reports the exact state of each sub-component (storage, providers, DB, AWS).
14. **Why include an original SVG brand mark instead of a government emblem?** Avoids implying official government endorsement while presenting a professional, domain-relevant visual identity.
15. **How are `localhost` and `127.0.0.1` handled in CORS?** Both approved local dev origins are allowlisted explicitly (`allow_credentials=False`), preventing wildcard `*` CORS exposure.
16. **How cleanly will Phase 3B add Amazon Bedrock?** Implement `BedrockLLMProvider(LLMProvider)` behind `core/model_router` plus `CostGuard` — zero changes required in frontend pages or API contracts.

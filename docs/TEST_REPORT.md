# Test & Verification Report (`docs/TEST_REPORT.md`)

**Last Updated:** 2026-12-23 (Phase 2B VERIFIED)

## Phase 2B · 23 December 2026 · VERIFIED

**Recovery evidence.** The earlier combined run collected the Phase 2A test module before its use as a fixture plugin, leaving seven cases without client or config. Module-local fixture registration first restored passing results. Recovery moved common fixtures to `tests/integration/conftest.py`, split builders into `case_support.py` and gave each case fixture its own schema, settings and storage. Both database environment variables are scoped to the runner. The checked public databases remained at zero operational cases. No test schemas or disposable restore databases remained.

| Measurement | Result and reproducible evidence |
|---|---|
| Focused then combined pytest | 7 passed in 18.68 s, then 57 passed in 69.48 s. The latter includes 35 PostgreSQL cases and the seven new checks. Zero failed or skipped. `tmp/focused-2b.log` and `tmp/full-2b.log`. |
| Storage recovery | Temporary orphan retained. Dry run reported the missing object. Matching stage recovered exactly once. Mismatch detected. Development dry run returned eight empty categories. |
| Backup drill | `test_backup_restore` used a synthetic source and disposable target. Two investigations, four versions, two matching references and one observation. Damaged backup copy rejected. |
| Web | Vitest 19 passed across 4 files, 0 failed or skipped. Strict TypeScript and Vite production build passed. `tmp/vit-final.log` and `tmp/build-final.log`. |
| Schema and static checks | Ruff, pip check and Alembic check clean. Single head `48ac695e0a1e`. Both manifests matched all 25 approved files. |
| Research | Five documents loaded into a gated sandbox. Operational library stayed at four. Ground-truth exclusion and disabled-mode rejection passed. |

**Preserved Chrome runs.** `tmp/browser-2b.log` shows successful desktop workflow and responsive checks at 1440×900, 1366×768, 768×1024 and 390×844. Zero console, HTTP or failed request entries. `tmp/regress.log` records the 2A regression with expected duplicate and conflict 409s and a simulated 503. The [20 captures](handbooks/assets/phase_2b/) predate the additional image event guards.

**New targeted Chrome run.** `scripts.browser_preview` introduced 650 ms latency and disabled cache. Desktop and mobile navigated away from pending PDF pages. Desktop also exercised historical image selection, PDF paging, two-pane swap and switching. The library unmounted the viewer at mobile width. Exactly three pending requests were superseded. Chrome emitted no cancellation events and there were zero unexpected errors. The original one-off page-2 ERR_ABORTED during fast navigation was not reproduced. See `tmp/preview-2b.log`. The classifier accepts only ERR_ABORTED for the exact marked image request.

**Publications.** Every page was rendered and inspected. The 19-page [handbook](handbooks/PHASE_2B_HANDBOOK.pdf) and 10-page [faculty edition](review/PHASE_2B_DOCUMENT_INTELLIGENCE_EVIDENCE.pdf) passed text, pagination and footer clearance checks. The local runner commands are in [session recovery](SESSION_RECOVERY.md).

---

## 1. Phase 0A Verification Executed

| Check ID | Description | Command / Method | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **CHK-0A-01** | Workspace & blueprint discovery | `Get-ChildItem`, `read_file` on 10-page blueprint | All 10 pages read, workspace inventoried | All 10 pages read; `BS/`, `docs/`, `Major Project.zip` verified | `VERIFIED` |
| **CHK-0A-02** | Dataset count & SHA-256 integrity vs `Major Project.zip` | Python SHA-256 comparison (prior session record) | 25 matched, 0 mismatches | `25 matched, 0 mismatches` | `VERIFIED` |
| **CHK-0A-03** | Visual inspection of all 25 dataset PNGs | `read_file` on all 25 images (prior session record) | Languages, discrepancies, watermarks confirmed | All 25 inspected; Indic-only bodies & cross-state typos recorded | `VERIFIED` |
| **CHK-0A-04** | Dataset manifest SHA-256 re-verification | Python script verifying `datasets/manifests/dataset_manifest.json` | 25/25 hashes match live PNGs | `Manifest doc count: 25` / `SHA-256 matches: 25 / 25` | `VERIFIED` |
| **CHK-0A-05** | Local toolchain availability check | Python package check + CLI checks | Identify installed vs missing tools | Python 3.13.2, `fpdf`, `pymupdf`, `PIL`, `matplotlib`, Node 22.20, Git 2.46, AWS CLI 1.44.78 present; `psql`, `tesseract`, `pytest`, `alembic` missing | `VERIFIED` |
| **CHK-0A-06** | Read-only AWS Console Home & IAM Dashboard check | Visible browser session (`ap-south-1` & IAM global) | Verify plan, displayed credits, expiry, IAM counts, zero mutations | Free Plan, `$200.00`, `18 Jun 2027`, `0` IAM users, `3` roles, `0` root keys, `0` MFA; unfinished IAM draft cancelled (`0` created) | `PARTIALLY VERIFIED` |
| **CHK-0A-07** | Official AWS docs lookup (Free Plan, Bedrock, Textract) | `search_web` against `docs.aws.amazon.com` | Accurate language/region/pricing baseline | Textract lacks `ta/kn/mr/te/bn`; Nova & Titan Embeddings V2 documented in `ap-south-1`; Free Plan `$200` / 6-mo confirmed | `VERIFIED` (docs only) |
| **CHK-0A-08** | Phase 0A PDF Handbook generation & visual check | `fpdf2` + `matplotlib` + `pymupdf` render check | Valid multi-page PDF with legible diagrams/tables | **VERIFIED** (`9 pages`, `785,808 bytes`; pages 1, 2, 3, 7, 8, 9 visually checked — zero clipping/overlap, exact TOC page numbers) | `VERIFIED` |

## 2. Phase 1A Automated & Live Browser Verification (`2026-12-19`)

| Check ID | Suite / Method | Command / Target | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| **CHK-1A-01** | Git ignore safety | `git check-ignore -v ...` | `.env`, `.venv/`, `node_modules/`, `.aws/`, `local_storage/`, `Major Project.zip`, `BS/DATASET/` ignored | `VERIFIED` |
| **CHK-1A-02** | Backend unit + API suite | `.\.venv\Scripts\pytest.exe` | `11 passed in 0.75s` (1 deprecation warning in Starlette TestClient) | `VERIFIED` |
| **CHK-1A-03** | Backend static lint | `.\.venv\Scripts\ruff.exe check core adapters apps/api tests` | `All checks passed!` (`0` errors) | `VERIFIED` |
| **CHK-1A-04** | Frontend typecheck | `npm run typecheck` (`tsc --noEmit`) | `0` errors | `VERIFIED` |
| **CHK-1A-05** | Frontend unit/integration | `npm run test` (`vitest run`) | `5 passed in 504ms` | `VERIFIED` |
| **CHK-1A-06** | Frontend production build | `npm run build` (`vite build`) | Built in `3.04s` (`205.32 kB` JS / `15.03 kB` CSS) | `VERIFIED` |
| **CHK-1A-07** | Live browser (4 viewports + routing) | `1440×900`, `1366×768`, `768×1024`, `390×844` | `0` overflow, `0` console errors, sidebar/drawer/refresh/Settings/Cases/`/docs` PASS | `VERIFIED` |
| **CHK-1A-08** | Backend offline & recovery | Stop port `8000` → Refresh → Restart → Retry | Clean amber `API Offline` alert → full recovery to `API Online` (`0` errors) | `VERIFIED` |
| **CHK-1A-09** | Phase 1A PDF Handbook validation | `fpdf2` + `pymupdf` preview inspection | `8 pages`, `914,817 bytes` visually checked | `VERIFIED` |

## 3. Phase 1B Automated & Live Browser Verification (`2026-12-22`)

| Check ID | Suite / Method | Command / Target | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| **CHK-1B-01** | Pre & Post SHA-256 originals | Python hash check on `BS/DATASET/` | **`25 / 25` BEFORE and `25 / 25` AFTER** (zero edits) | `VERIFIED` |
| **CHK-1B-02** | Dataset build & integrity engine | `scripts/build_dataset_artifacts.py` | `verified=25/25, errors=0, warnings=0, thumbs=25, candidates=9` | `VERIFIED` |
| **CHK-1B-03** | Backend pytest (incl. Phase 1A reg.) | `.\.venv\Scripts\pytest.exe` | **`22 passed in 2.11s`** (`0` failures) | `VERIFIED` |
| **CHK-1B-04** | Backend ruff lint | `.\.venv\Scripts\ruff.exe check core adapters pipelines eval apps/api tests` | **`All checks passed!`** (`0` errors) | `VERIFIED` |
| **CHK-1B-05** | Frontend typecheck / Vitest / build | `npm run typecheck; test; build` | `0` TS errors · **`8 passed`** (`2` files) · built `238.35 kB` JS | `VERIFIED` |
| **CHK-1B-06** | Live browser (4 viewports + pages) | `1440×900`, `1366×768`, `768×1024`, `390×844` | `0` overflow, `0` console/HTTP `>=400`, `25/25` thumbs, viewer zoom/next, review, revalidate, Dashboard reg. PASS | `VERIFIED` |

## 4. Phase 1C Automated, Database & Live Browser Verification (`2026-12-23`)

| Check ID | Suite / Method | Command / Target | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| **CHK-1C-01** | PostgreSQL cluster & Alembic drift | `pg_isready.exe -h 127.0.0.1 -p 5433`, `alembic current`, `alembic check` | `accepting connections`, `f2b5a89ff442 (head)`, `No new upgrade operations detected.` | `VERIFIED` |
| **CHK-1C-02** | Disposable rollback & backup/restore | `bhoomisetu_test` downgrade/upgrade; `pg_dump` -> `pg_restore` (prior session) | `24` tables clean; `83.1 KB` dump restored `5/25/0/0` counts into disposable DB | `VERIFIED` (prior session) |
| **CHK-1C-03** | Dataset SHA-256 & idempotent sync | SHA-256 script + `sync_dataset_metadata.py` | `25/25` SHA-256 exact match; Run 1 `1/5/25`, Run 2 `0/0/0` (`1/5/25` unchanged) | `VERIFIED` |
| **CHK-1C-04** | Backend pytest (incl. PG 16 & ledger) | `.\.venv\Scripts\python.exe -m pytest -v` (with `BHOOMISETU_TEST_DATABASE_URL`) | **`29 passed in 8.98s`** (7 real PG tests, 20 financial cases, 8-thread lock test) | `VERIFIED` |
| **CHK-1C-05** | Backend ruff lint | `.\.venv\Scripts\python.exe -m ruff check apps/api core adapters pipelines tests` | **`All checks passed!`** (`0` errors; `scripts/build_dataset_artifacts.py` has 8 unused `noqa` hints) | `VERIFIED` |
| **CHK-1C-06** | Frontend typecheck / Vitest / build | `npm run typecheck; npm run test; npm run build` | `0` TS errors · **`8 passed`** (`2` files) · built `242.15 kB` JS / `19.28 kB` CSS | `VERIFIED` |
| **CHK-1C-07** | Live DB/budget/sync API checks | `Invoke-RestMethod` on `/database/status`, `/database/summary`, `/budget/summary`, `/datasets/sync/status` | All 4 returned HTTP 200: `connected`, `f2b5a89ff442`, `1/5/25/0/0`, `$120/$80/$110/$0` | `VERIFIED` |
| **CHK-1C-08** | Live browser (4 viewports + degraded/recovery) | `1440×900`, `1366×768`, `768×1024`, `390×844` + stop/start PG | `0` overflow, `0` console/HTTP errors; `disconnected` / `manifest_readonly_fallback` & recovery PASS | `VERIFIED` |
| **CHK-1C-09** | Phase 1C Handbook & Evidence PDFs | `generate_phase1c_pdfs.py` + `pymupdf` preview inspection | `PHASE_1C_HANDBOOK.pdf` (`6` pp, `920,777 B`) & `PHASE_1C_DATABASE_RESEARCH_EVIDENCE.pdf` (`5` pp, `1,104,403 B`) | `VERIFIED` |

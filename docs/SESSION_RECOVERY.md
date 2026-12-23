# Session recovery · Phase 2B VERIFIED

**23 December 2026 · Stop at this checkpoint.** No open Phase 2B blocker. The next action is to review the [handover](handovers/PHASE_2B_HANDOVER.md) or run the local demonstration. Phase 2C and 3A are NOT STARTED. Await explicit authorization before new development. No Git commit or push. This workspace includes untracked source. Preserve it in place.

## Final state

- PostgreSQL 16.11 at `127.0.0.1:5433`. Both `bhoomisetu_dev` and `bhoomisetu_test` report `48ac695e0a1e` following `36a0bb7501d3`. There are 29 public tables including Alembic. Both retain 25 dataset records, zero investigations. No test schemas or restore databases left. Do not reset, replay migrations or touch port 5432.
- UI `http://127.0.0.1:5173/documents`, API `http://127.0.0.1:8000` and Swagger `/docs` running at handover. Private storage `%LOCALAPPDATA%\BhoomiSetu\documents`. Preserve backups under `evidence-backups`. Use local data only. AWS execution disabled. Application ledger USD 0. Project cap USD 120, reserve USD 80, personal and phase spend USD 0.
- Last work completed shared test fixtures, image identity protection, Chrome latency verification, visual validation of 19 technical and 10 faculty pages, and governance. [Prior working milestones](handovers/PHASE_2B_RECOVERY_HISTORY.md) and [test report](TEST_REPORT.md) retain the earlier results.

## Changed areas

`migrations/versions/48ac695e0a1e*`, `core/db` models, case and document services, `evidence_storage.py`, configuration, adapters, `core/contracts/ocr_input.py`, API evidence and cases routes, schemas, React UploadQueue, DocumentLibrary, EvidenceViewer, EvidencePane, workspace and navigation. See `scripts/evidence.py`, four evidence PowerShell entry points, `scripts/browser_phase2b.py`, `scripts/browser_preview.py`, `scripts/verify_phase2a.py`, `tests/integration`, `apps/web/src/test/Evidence.test.tsx` and `scripts/publish_phase2b.py`. Updated governance, architecture and handbooks.

## Resume in PowerShell

Read `AGENTS.md` and the startup records. Verify the workspace and existing state first.

```powershell
Set-Location -LiteralPath 'C:\Users\Win11\OneDrive\Desktop\BhoomiSetu'
git status --short
$env:PYTHONPATH = ".;apps\api"
# Only if the project servers are stopped
.\scripts\start-dev.ps1
Invoke-RestMethod http://127.0.0.1:8000/api/v1/system/database/status
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic heads
.\.venv\Scripts\python.exe -m alembic check
.\scripts\reconcile-evidence.ps1
```

Use `.\scripts\stop-dev.ps1` only to stop the project's app servers. Repeat verification as needed. The historical runner name collects all backend tests. Browser scripts use isolated ports 8127 and 5177. Run one at a time.

```powershell
.\.venv\Scripts\python.exe -m scripts.verify_phase2a
.\.venv\Scripts\python.exe -m ruff check .
Push-Location apps\web
npm.cmd test
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe -m scripts.browser_preview
# Full demo refreshes the screenshot set
.\.venv\Scripts\python.exe -m scripts.browser_phase2b
```

**Evidence** · Focused 7 passed. Combined 57 passed including 35 PostgreSQL. Vitest 19 passed. Zero failures or skips. Ruff, type check, production build, pip check and Alembic drift passed. All 25 approved originals matched both manifests. Four browser sizes passed. Three deliberately superseded requests in the targeted latency run, zero reported cancellations and zero unexpected errors. Tested isolated restore with four versions and two references. Development reconciliation clean.

**Limits** · Single local actor, whole-file reselection after refresh, one group label, manual review of uncertain files, trusted isolated restore only. No live restore, OCR, AI reasoning, authenticated multi-user access, automated discrepancies or cloud operations. See the [handbook](handbooks/PHASE_2B_HANDBOOK.pdf) and [faculty evidence](review/PHASE_2B_DOCUMENT_INTELLIGENCE_EVIDENCE.pdf).


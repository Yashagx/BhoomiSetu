# Archived working checkpoints through Phase 2B

Historical sequence only. Use [the current checkpoint](../SESSION_RECOVERY.md) for active instructions. Entries below include earlier, superseded test outcomes and plans.

# Phase 2B · IN PROGRESS · 23 December 2026
Authorized through Phase 2B only. Both databases at 36a0bb7501d3 with 25 dataset documents and zero investigations. Added ORM definitions for batch manifests, manual observations, document state and version integrity. Next generate and validate incremental migration then implement services, UI, tests and handbooks. No new tests run. Prior checkpoint follows.

Migration VERIFIED. 48ac695e0a1e is the only head. Tested upgrades in a disposable schema with a pre-existing case and on both local databases. 29 tables each, 25 dataset records retained. No Alembic drift. Updated local expected revision. Next add journaled uploads and APIs. Resume via .venv\Scripts\python -m alembic current, do not replay migrations.

Backend milestone. Added apps/api/app/api/v1/evidence.py, core/db/evidence_storage.py, core/contracts/ocr_input.py, expanded case APIs and schemas, local storage, scripts/evidence.py and PowerShell entry points. Test run 56 passed and restore failed. Restricted pg_restore to public schema and reran all seven new tests successfully including two disposable databases, 4 versions and 2 references. Dry run clean. Next finish upload queue, library, viewer and observations, run full suite and visible Chrome, publish evidence.

UI implemented in apps/web/src/pages/{DocumentLibrary,EvidenceViewer,EvidencePane,UploadQueue,CaseDocuments,CaseWorkspace}. Updated router, dashboard, services, layout, styles and React Router flags. TypeScript and 13 existing Vitest tests passed. Next run scripts.browser_phase2b, add UI tests, run final suites and publish PDFs.

Recovery · 23 December. Existing logs show Phase 2B and 2A browser passes across four viewports and 19 Vitest passes. Shared fixtures moved to tests/integration/conftest.py with case_support.py and fresh per-test schemas. Focused pytest 7 passed in 18.68 s including backup/restore. Both public DBs at 48ac695e0a1e, 29 tables, 25 dataset records, 0 cases. Both SHA-256 manifests matched 25/25. Running full suite and rapid preview smoke. Remaining work includes publication, governance and live app checks.

Full regression · 57 pytest passed in 69.48 s including 35 PostgreSQL tests, 19 Vitest passed, Ruff, pip check, TypeScript + Vite passed. No Alembic drift, local reconciliation dry run empty. Restarted project dev servers on 5173/8000 with head 48ac695e0a1e. Verified local ledger USD 0. Added image load identity guard, keyed thumbnails and legacy previews. Next complete focused latency smoke scripts.browser_preview and publish Phase 2B documents.

Visible Chrome latency regression PASS on desktop and mobile, 650 ms synthetic latency. Three in-flight previews deliberately replaced or unmounted. Chrome reported zero cancellations on this run and no unexpected errors. Earlier fast-navigation ERR_ABORTED not reproduced. Existing full 4-size browser logs retained. Next finish handbook and faculty PDFs with visual proof, update governance and close 2B.

Publications completed. Rendered and visually inspected all 19 technical handbook pages including 20 viva answers and all 10 faculty evidence pages in tmp/phase2b-proof. Confirmed page counts, text and footer clearance. Next update governance and handover, verify local health and deliverable links, stop at Phase 2B.

# Session checkpoint · Phase 2A VERIFIED · 23 December 2026

**Last completed** · Recovered the interrupted work, verified case management and research isolation, published and visually checked 14 handbook pages and 9 faculty pages. Updated governance and handover. No commit or push. The untracked workspace on main is the working copy.

**Next action** · Read AGENTS.md and the startup records. Verify local health if resuming a demonstration. Stop at Phase 2A until the owner authorizes Phase 2B. No pending Phase 2A blocker.

## Changes and checkpoints

1. Recovered the existing ORM and `36a0bb7501d3` migration after `f2b5a89ff442`. Both PostgreSQL public schemas matched the single head. Only a formatting blank line changed in the revision.
2. Repaired `core/db/{case_service,document_service,repositories,session}.py`, settings, local storage, land preparation adapter and `apps/api` case routes, schemas, capabilities and requirements. Backend suite grew from 29 to 50 tests.
3. Updated `apps/web/src` routes, layout, Dashboard, Explorer, case pages, services, styles and tests. Updated `scripts/start-dev.ps1`. Added `scripts/{verify_phase2a,browser_phase2a,publish_phase2a}.py` and tool requirements. Added integration tests and a test DB guard.
4. Published `docs/handbooks/PHASE_2A_HANDBOOK.*`, `docs/review/PHASE_2A_INVESTIGATION_RESEARCH_EVIDENCE.*`, `docs/handbooks/assets/phase_2a/` and `docs/handovers/PHASE_2A_HANDOVER.md`. Updated README, state, status, architecture, database docs, roadmap, traceability, decision log, master handbook, phase handover and next steps.

## Local baseline and evidence

- PostgreSQL 16.11, 127.0.0.1 port 5433, `bhoomisetu_dev` and `bhoomisetu_test`. 27 public tables each. Zero operational dev cases or uploads. Private documents under `%LOCALAPPDATA%\BhoomiSetu\documents`.
- http://127.0.0.1:5173 and http://127.0.0.1:8000/docs returned 200. Local research mode enabled. Application ledger USD 0.00. Keep AWS disabled.
- 50 pytest passed including 28 integration tests. 13 Vitest passed. Ruff, TypeScript and Vite passed. Chrome workflow plus 10 routes at 4 widths passed. Expected 409 and 503 diagnostics only. 20 captures. 25/25 match each manifest.
- Initial pytest scratch permissions required an authorized run outside the Windows sandbox. The test runner now creates a disposable schema under the test database. Earlier Phase 2A test-only fixture rows were removed. The development database was never used for test writes.

## PowerShell resume from the workspace root

```powershell
$env:PYTHONPATH = ".;apps\api"
.\.venv\Scripts\python.exe -m alembic heads
# Start only if the project servers are stopped.
.\scripts\start-dev.ps1
Invoke-RestMethod http://127.0.0.1:8000/api/v1/system/database/status
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m scripts.verify_phase2a
.\.venv\Scripts\python.exe -m ruff check .
Push-Location apps\web
npm.cmd test
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe -m scripts.browser_phase2a
```

## Explicit limits

Use only local research data. No shared-user security, automated recovery after process death, bulk intake, OCR, model processing, graph or orchestration. No human-verified labels. React Router emits future flag notices in Vitest. Do not infer legal validity or model accuracy from preparation. See [handover](PHASE_2A_HANDOVER.md).

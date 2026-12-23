# Investigation management

**Technical and operating handbook · Phase 2A · VERIFIED**

Yash Agarwal · SRM Institute of Science and Technology  
Kattankulathur Campus, Chennai · Review 1 on 9 January 2027

BhoomiSetu AI is an LLM/SLM-powered, domain-specialized multi-agent intelligence framework under development. This phase provides a local evidence collection workflow for human investigators.

![Dashboard](assets/phase_2a/12_dashboard.png)
*The isolated exercise contains one fictional investigation. The normal development database remained empty.*

### Scope of this edition

Pages 2–4 cover startup, case creation and the workspace. Pages 5–10 explain persistence, APIs, file handling, readiness and research isolation. Pages 11–12 cover verification and troubleshooting. Pages 13–14 provide viva practice.

> The investigator remains responsible for review. Phase 2A performs no OCR, inference, ownership determination, fraud assessment, compensation assessment or other legal decision.

---

## 01   Start the local application

Use Windows PowerShell in the existing project root. The existing virtual environment, local database configuration and installed web dependencies are assumed. Keep configuration private.

```powershell
Set-Location "$HOME\OneDrive\Desktop\BhoomiSetu"
$env:PYTHONPATH = ".;apps\api"
.\.venv\Scripts\python.exe -m alembic heads
.\scripts\start-dev.ps1
```

The launcher checks the existing project cluster and starts it if stopped and port 5433 is free. It starts FastAPI and Vite with research mode enabled for local demonstrations. Skip startup when the services are already running.

| Local address | Purpose |
|---|---|
| http://127.0.0.1:5173 | Dashboard and investigator navigation |
| http://127.0.0.1:8000/health | API liveness |
| http://127.0.0.1:8000/docs | Interactive contracts |
| http://127.0.0.1:8000/api/v1/system/database/status | Connection and revision check |

### Confirm the environment

1. Open System Status. Confirm PostgreSQL is connected at `36a0bb7501d3` and the financial safeguards show AWS disabled.
2. Check Dataset Integrity. The approved collection contains 25 source PNGs across five cases.
3. Open Investigations. Empty operational counts are expected on the verified development baseline.

Use `.\scripts\stop-dev.ps1` to stop project web processes. The cluster lives separately at `%LOCALAPPDATA%\BhoomiSetu\pgdata16`. Leave port 5432 and unrelated services alone.

> For a repeatable demonstration without changing development counts, use the browser script on page 11. A manually saved operational case persists even after archival.

---

## 02   Create an investigation

Select **Investigations → New Investigation**. The first step captures a title of at least three characters, the purpose, investigation type and priority. Unicode is supported. Drafts may have incomplete location or evidence details.

![Creation form](assets/phase_2a/01_details.png)
*Fictional highway widening exercise. The chosen priority affects sorting and the case header.*

### Record the location

Enter the state, district, taluk or tehsil, village and country. Add separate parcel references for separate plots. In the teaching example, enter `18/A` and `18/B`. These are fictional references.

### Review before saving

Back preserves the entered values. Check spelling and references, then select **Create investigation** once. A request key protects retries. PostgreSQL assigns the number after the server validates the request. Refresh the workspace and confirm it persists.

> The seven choices cover land acquisition, land records, due diligence, ownership claims, surveys and boundaries, infrastructure projects and other investigations. Priorities are LOW, MEDIUM, HIGH and URGENT.

---

## 03   Work with saved records

Search by case number, title, description, district or village. State uses a case-insensitive exact match. Combine status and priority filters. Sort by update time, creation time, case number, title or priority. The UI displays eight records per page.

![Activity](assets/phase_2a/08_activity.png)
*The activity tab reads case-specific audit events. The upload also records the transition out of draft.*

### Workspace controls

- **Overview** shows jurisdiction, references, record version, preparation checks and recommended action. Edit details or append another parcel.
- **Documents** accepts one file at a time. Open Preview & versions to inspect earlier submissions or add a revision.
- **Notes** accepts general observations, follow-ups, review comments and document requests. Resolve a request explicitly when addressed.
- **Activity** shows the latest events first. Notes display oldest first.

Archive requires a reason. The archived workspace is read-only. Select **Include archived**, open the record and choose **Restore** to return to the prior supported state. The original number remains in place.

---

## 04   Architecture and database

<div class="flow"><b>React forms</b> → <b>FastAPI</b> → <b>Case services</b> → <b>PostgreSQL</b></div>

`apps/web/src/services/cases.ts` uses the shared JSON client. Multipart requests pass the browser-generated boundary. FastAPI routes in `apps/api/app/api/v1/cases.py` validate input and output through `app/schemas/cases.py`. The document service also writes through the storage adapter.

### Recovery boundary

The interrupted implementation already contained the ORM changes, services, schemas and routers. The single chain was `f2b5a89ff442 → 36a0bb7501d3`. Both databases were already at the head. No upgrade or downgrade ran against either public schema. Ruff removed one extra blank line in the migration. Its DDL is unchanged.

| Table or constraint | Role |
|---|---|
| `case_number_sequences` | One counter per India calendar year |
| `case_parcel_references` | User-entered identifiers and optional original area |
| `case_notes` | Categorized text and local author |
| `investigation_cases` | Type, jurisdiction, archive, version, replay and idempotency fields |
| `documents` and `document_versions` | Current pointer, version metadata and unique case plus SHA-256 |
| `audit_events` | Case foreign key and structured activity |

### Allocation and concurrency

A PostgreSQL `INSERT ... ON CONFLICT ... DO UPDATE ... RETURNING` increments the year row. A six-digit suffix follows the year. A transaction-scoped advisory lock serializes identical creation keys. An audit digest distinguishes changed payloads.

A writer locks the case row before comparing `expected_version`. A mismatch returns 409. Notes, parcel additions and uploads also advance the case version. A failed transaction rolls back counter, metadata and audit writes together.

---

## 05   API reference

Use the prefix `/api/v1/cases`. Here `/{id}` is a case UUID. The readable case number is a search key. Static statistics are registered before dynamic UUID routes.

| Method and suffix | Contract |
|---|---|
| POST collection | JSON title required. Optional description, type, priority, location, parcels and `idempotency_key`. Returns 201 or 200 on replay. |
| GET collection | `search`, `state`, `district`, `status`, `priority`, `investigation_type`, date bounds, archive and sandbox flags, `sort_by`, `sort_order`, `page` and `page_size` from 1 to 100. |
| GET `/statistics` | Operational totals and five most recently updated active records. Sandbox count is separate. |
| GET or PATCH `/{id}` | Details or partial edit with `expected_version`. |
| POST `/{id}/transition` | Send `target_status` and `expected_version`. |
| POST `/{id}/archive` or `/restore` under the case | Supply version. A reason of 3–500 characters is required for archive. |
| GET `/{id}/summary` | Case, parcels, readiness and note and document counts. |
| GET `/{id}/readiness` or `/{id}/activity` | Checklist or timestamped events. |
| GET or POST `/{id}/parcels` | List or append a parcel identifier. |
| GET or POST `/{id}/notes` | List or add category and content up to 4,000 characters. |
| POST `/{id}/notes/{note_id}/resolve` | Close an open request with an audit event. |

### Example creation body

```json
{"title":"Fictional corridor F-04","priority":"HIGH",
 "state":"Tamil Nadu","district":"Chengalpattu",
 "parcels":[{"parcel_reference":"18/A"}]}
```

Errors carry `error_code`, `message` and `request_id`. Inspect the running OpenAPI schema for the complete field definitions.

---

## 06   Collect and preserve evidence

![Upload](assets/phase_2a/05_upload.png)
*A locally created teaching PDF after validation. The file row shows its category, size, version and digest.*

### Input checks

For `/{id}/documents` use GET to list or POST multipart `file` and `document_type`. Optional text fields include issuing authority, primary language and notes. The default limit is 15 MiB per file and 25 logical documents per investigation. The route reads at most the limit plus one byte from the parsed upload.

Reject empty files, directory segments, unsafe names, unsupported extensions, inconsistent declared MIME types and mismatched signatures. A user filename is display metadata only.

- **PNG and JPEG** use Pillow verification and full decoding. The default limits are 12,000 pixels per side and 40 million pixels in total. Animated images are rejected.
- **PDF** uses strict pypdf parsing, rejects encryption and invalid page counts, checks page dimensions and renders the first page. The default limit is 50 pages. PDFium renders preview pages under a lock.

Settings in `core/configuration/settings.py` define these limits. Parsing checks are technical safeguards. They cannot establish document authenticity.

---

## 07   Versions and failure handling

Set `D` to `/api/v1/cases/{id}/documents/{document_id}`. GET `D` returns metadata. GET `D/versions` lists versions newest first. POST `D/versions` accepts another multipart file and preserves the previous object.

### Evidence path

1. Lock the parent case and reject writes to archived investigations. Verify that the document belongs to the supplied case.
2. Compute SHA-256 over the original bytes. Reject duplicate content anywhere in that case’s version history. Identical content in another investigation is permitted.
3. Create a UUID-based path with exclusive creation. On this Windows installation the default evidence root is `%LOCALAPPDATA%\BhoomiSetu\documents` outside the OneDrive workspace. Explicit custom paths should also remain private.
4. Add metadata, update the version pointer, and append the event in one database transaction. On handled failure, compensate by removing only objects created by that operation.
5. GET `D/preview?version_number=1&page=1` checks the stored digest. Images return their validated content. PDF pages return PNG pixels. Responses specify no-store, nosniff and a restrictive content policy.

### Residual risk

PostgreSQL and the filesystem have separate durability boundaries. An abrupt process death or ambiguous commit requires manual reconciliation. Compare version keys and checksums before any recovery action. Retain both database and file backups together. The database backup alone contains no uploaded bytes.

> A matching hash establishes byte consistency against the recorded version. It cannot authenticate an issuer. A 404 protects against looking up a document through an unrelated case. This local prototype still needs user authentication and authorization before any shared deployment.

---

## 08   Interpret readiness

![Readiness](assets/phase_2a/07_workspace.png)
*Seven of eight items were complete after one survey upload. Ownership record and sale deed remained absent.*

The service divides completed checks by applicable checks and rounds to a whole percentage. The present profile uses eight checks. Title, purpose, state plus district, a parcel, supporting files, technical validation, expected category coverage and absence of open requests each count once.

The example shows 88% because 7 ÷ 8 equals 87.5%. The missing categories together affect a single check. Edit the research profile in `adapters/domains/land_acquisition/preparation.py`. The categories are illustrative and carry no statutory force.

### Lifecycle

DRAFT can enter COLLECTING_DOCUMENTS manually or on first upload. Collection can return to draft or move to READY_FOR_ANALYSIS with a validated document and no technical failures. Ready can return to collection. The remaining checklist items guide human preparation.

PROCESSING, UNDER_REVIEW and COMPLETED are reserved. A readiness percentage conveys no legal confidence, AI accuracy or conclusion.

---

## 09   Replay an approved case

Open Dataset Explorer in local research mode. Select one state and confirm the case identifier. Choose **Create Research Sandbox Investigation**. A server-side research gate also protects listing and access to replayed cases.

![Sandbox](assets/phase_2a/15_sandbox.png)
*The five-document Tamil Nadu replay in the isolated test schema. The label and version identify the source.*

### Provenance boundary

POST `/api/v1/research/sandbox/cases` with `dataset_case_id` set to `CASE-TN-001`. The service selects five distinct approved synthetic records from manifest v1.0.0 and verifies the originals under `BS/DATASET` before saving private copies.

The case retains the source case ID and dataset version. Version metadata carries `source_dataset_document_id`. No annotation files, expected answers, evaluation notes or candidate discrepancies enter the investigation. Text printed in the approved source images remains intact.

Each deliberate replay gets a new number. No replay occurs on startup. Dashboard and database operational counts exclude synthetic records. Disable research mode to block replay access.

---

## 10   Reproduce the checks

Run from the repository root. The optional publication tools are listed in `scripts/requirements-phase2a.txt`. The browser runner uses locally installed Chrome and requires a desktop session.

```powershell
$env:PYTHONPATH = ".;apps\api"
.\.venv\Scripts\python.exe -m scripts.verify_phase2a
.\.venv\Scripts\python.exe -m ruff check .
Push-Location apps\web
npm.cmd test
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe -m scripts.browser_phase2a
.\.venv\Scripts\python.exe -m scripts.publish_phase2a
```

| Executed check | Result on 23 December 2026 |
|---|---|
| pytest | 50 passed in 22.00 s, including 28 integration tests. No skips or warnings reported. |
| Ruff, TypeScript and Vite | Repository check clean, type check and production build passed. |
| Vitest | 13 passed across three files. React Router v7 future flag notices remain. |
| PostgreSQL | Both existing databases at head. Both drift checks clean. Fresh test schemas upgraded through both revisions. |
| Manifest integrity | 25/25 matched each of the original and v1.0.0 manifests. |
| Visible Chrome | Desktop workflow passed. Ten routes checked at 1440×900, 1366×768, 768×1024 and 390×844. |

The final runners use a random temporary schema inside `bhoomisetu_test`, scoped storage and cleanup. Browser ports are 5177 and 8127. A closed test port simulates database loss. Two expected 409s and one 503 appeared in Chrome. No unexpected errors, network failures or page-width overflow were observed.

---

## 11   Troubleshoot and demonstrate

![Conflict](assets/phase_2a/11_conflict.png)
*Another writer changed the record. The stale editor receives a conflict and can reload the latest version.*

| Symptom | Investigator action |
|---|---|
| 409 version conflict | Preserve the unsaved text separately, reload, compare, then reapply intentional changes. |
| 409 identical checksum | Inspect existing versions. Renaming the same bytes cannot make them new evidence. |
| 422 invalid upload | Check type, size, dimensions and encryption. Preserve the source. |
| 503 database or disk | Check port 5433 and the private evidence directory. Retry after recovery. No in-memory save occurs. |
| 403 sandbox | Check local research mode. The production restriction must remain in place. |

### Short review demonstration

Create a draft, refresh, add a note and upload a survey PDF. Check readiness and try a duplicate. Archive, restore and replay Tamil Nadu. Compare operational counts.

---

## 12   Viva practice · Design

### 1. What has been implemented?

A local investigation workspace that records case context, document versions and a reproducible audit trail for human review.

### 2. What makes the investigation number unique?

A PostgreSQL counter row for the India calendar year is atomically incremented. A unique case-number constraint also protects the table.

### 3. Why avoid reading the largest case number?

Two sessions can see the same largest number before either inserts. The counter update serializes allocation.

### 4. How can a client retry a timed-out creation?

Send the same body and creation key. The server serializes the key and returns the existing case on a matching replay.

### 5. What stops two edits from overwriting each other?

The writer locks the row and checks the expected version. Only a matching writer proceeds.

### 6. Why record an audit event inside the transaction?

The business change and its history must either both commit or both roll back.

### 7. Why keep parcel references separate?

A road corridor may cross multiple plots. Separate rows preserve independent identifiers without forcing premature entity resolution.

### 8. What happens on archive?

The case records its previous status, reason and archive time. Evidence and history remain readable.

### 9. What does ready mean?

The minimum technical document condition passed. Further human preparation can still be necessary.

### 10. How does an outage affect writes?

The API returns an unavailable response. Investigators retry against persistent storage after recovery.

---

## 13   Viva practice · Evidence

### 11. Why check the MIME type and the content?

A client can mislabel bytes. The extension, declared type, signature and decoder must agree.

### 12. Why bound image pixels separately?

A compressed image can consume far more memory when decoded. Pixel limits apply before full decoding.

### 13. What does SHA-256 measure?

It gives a digest of a specific byte sequence for comparison on ingestion and retrieval.

### 14. How does a revision preserve the original?

A new object and a new version row are added. The current pointer advances while earlier versions remain available.

### 15. Why rasterize a PDF preview?

The browser receives pixels for the selected page without opening the original PDF or enabling document actions.

### 16. Is preparation a legal measure?

No. It counts project-defined checks. A reviewer must evaluate both relevance and legal meaning independently.

### 17. How is a document request closed?

An investigator resolves a specific request. A separate event records closure while the original note remains available.

### 18. Why isolate the sandbox?

Synthetic exercises would otherwise inflate operational statistics and could introduce evaluation answers into a future pipeline.

### 19. How much research accuracy was demonstrated?

No accuracy experiment was conducted. All 25 source annotations still require human verification.

### 20. What comes next?

Phase 2B is proposed for advanced document organization and bulk workflows after authorization. Cloud integration and intelligence remain deferred.

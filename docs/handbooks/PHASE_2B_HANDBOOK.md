# A field guide to document evidence

**Phase 2B technical handbook** · 23 December 2026  
Yash Agarwal · SRM Institute of Science and Technology · Kattankulathur

A reviewer receives five files for a proposed road widening. Two forms report different areas. A week later the register is revised. Can a second reviewer open the exact evidence behind the first observation and repeat the comparison?

![Two source records](assets/phase_2b/09_comparison.png)
*Fictional corridor F-04. The highlight marks the investigator's selection.*

### The learning objective

Trace one record from selection to a stored version, a cited page and a recoverable backup. Distinguish the questions “Can I read this file?”, “Has it changed?” and “Does the information establish a fact?”. Only the first two have technical checks in this release.

> The project supports human review. The exercise uses invented teaching records. No OCR, model inference, ownership determination or automated finding occurs.

---

## System and data model

<div class="flow"><b>React queue</b>→<b>FastAPI validation</b>→<b>Private files</b>→<b>PostgreSQL commit</b></div>

The browser identifies a set of files and records investigator choices. FastAPI validates submissions one at a time within each transaction. PostgreSQL holds the catalogue and activity history. The local storage provider holds the bytes. A small disk journal bridges the gap between publication and commit.

### Incremental migration

`48ac695e0a1e` follows `36a0bb7501d3`. PostgreSQL 16.11 on loopback port 5433 reports 28 application tables plus Alembic metadata in each public schema.

| Structure | Role in the workflow |
|---|---|
| New `upload_batches` | Case, request fingerprint and a bounded JSONB list of item identities and results. |
| New `human_observations` | Human description, category, review state and two source references. |
| Extended `documents` | Review state, group, revision, archival time and reason. |
| Extended `document_versions` | Replacement reason, integrity outcome and verification time. |
| Existing pages and references | Exact source version, page, checksum and optional box. |
| Existing cases and audit events | Scope, history, archive and batch events. |

### Where to read the code

Start with `apps/api/app/api/v1/evidence.py` and `cases.py`. Follow a file into `core/db/document_service.py` and `evidence_storage.py`. Corresponding React pages live under `apps/web/src/pages`. The public case routes remain compatible with Phase 2A.

---

## Review a batch before sending

Open Investigations, select the case, then Documents. Drop files on the outlined target or activate **Choose files** with a keyboard or touch. The queue retains the local selection for review. Remove incorrect entries before confirming.

![Batch review](assets/phase_2b/02_review.png)
*One bulk category can be corrected separately for each item.*

### Three separate limits

- The review manifest holds up to 200 entries. An investigation defaults to 25 active documents. Archived records do not consume an active slot.
- Each file defaults to 15 MiB. The server supplies the current capacity and file limit to the queue.
- Two browser workers transfer eligible files. `await Promise.all([worker(), worker()]);` starts those two workers only. Each consumes items from the shared queue.

The bar measures bytes sent when the browser reports a length. It cannot indicate that a database commit succeeded. Wait for the validation result.

---

## What happens to a bad file?

![Five item outcomes](assets/phase_2b/03_partial.png)
*The run retained three files. One matched existing bytes and one lacked a valid header.*

### Independent decisions

The client screens names, size and extensions. The server checks the received byte count and SHA-256 against the manifest, then inspects signatures, declared MIME type, decoding and limits. It rejects unsafe paths, empty files, malformed images and encrypted or unreadable PDFs.

Defaults allow 40 million pixels, at most 12,000 pixels on either image axis and at most 50 PDF pages. Settings can reduce these ceilings. A duplicate check covers every recorded version in this case, including archived evidence.

### Why a sibling survives

Each submission owns its transaction. A PostgreSQL case lock serializes capacity and duplicate checks. Item changes carry a reason. Once all items have outcomes the activity stream records aggregate counts. A successful retry can update that outcome.

---

## Resume an interrupted submission

![A recoverable write failure](assets/phase_2b/04_retry.png)
*The isolated test forced an unavailable storage provider for one extra document.*

1. Open **Recent batches** after refresh. Compare the counts to the file list. The server retains the manifest and outcomes.
2. Reselect the original local file for a queued or failed item. The browser checks name, size and digest. The server independently verifies the uploaded bytes.
3. Retry one eligible item or all remaining eligible items. Cancel pending items when the request is no longer needed.

The browser loses access to local file handles on refresh. A retry transfers that file again. It cannot continue from the last byte. The test recovered Sketch.png and finished with four distinct files.

> The batch UUID and request digest identify the original submission. A changed registration using the same key returns 409. A completed item returns its stored result on replay.

---

## Navigate the library

![Case library](assets/phase_2b/05_library.png)
*Case scope includes an integrity summary across versions.*

The main Documents link opens the operational library. The workspace link narrows it to a case. Synthetic cases require research mode and explicit case scope. The library paginates on the server, renders small previews lazily and offers a table for scanning similar filenames.

### Reproduce a selection

Search for Survey, choose PDF and inspect the single result. Open Filters to narrow by case, state, group, category, upload date, review or integrity. Dates use Indian local time. Sort by date or filename and reset filters when changing tasks.

**Classification, grouping and review** stores one group label per document. The investigator can revise a category such as Patta, Khatian or Pahani, supply a language hint and mark review progress. These choices have no automatic legal significance.

---

## Inspect images and PDFs

![PDF second page](assets/phase_2b/08_pdf.png)
*The example opens page two of a locally generated survey annexure.*

Use the arrows and page thumbnails to reach the requested page. Fit width helps with fine text. Fit page restores context. Pan by dragging, use fullscreen when needed and expand metadata for the filename, timestamp and hash. Focus the page for **+**, **−**, **0**, **R** and arrow shortcuts.

PDFium renders the requested PDF page locally. A process lock serializes renderer access. The long side is capped at 1,600 pixels with scale at most 2. The browser receives a raster preview. It never opens an embedded PDF action. Small version-specific thumbnails have private five-minute caching.

The active image uses the requested URL as a React key. A late load event must belong to the active image before it can update dimensions. Switching pages hides the incoming page until it loads. This flow creates no blob URLs.

---

## Compare and cite both sources

Choose Compare and select the left and right records. Each pane has its own page and version. Link zoom for coordinated scaling. Swap exchanges selections. On narrow screens the panes stack. Compare two different versions of one record by opening its history.

![Observation entry](assets/phase_2b/10_observation.png)
*The investigator typed the observation and requested clarification.*

Write what the pages show and where the difference appears. Include the units. Choose an observation category and review state. Use **Save observation**. A case event records the action. Reopen sources from the saved observation to check both versions and page numbers.

The server checks case membership, page bounds, two distinct versions and file integrity before saving. A human observation is a review record. It supplies neither an AI result nor a confirmed discrepancy.

---

## Map a rectangle to its source page

Select region, then drag on the visible page. Clear region removes a pending rectangle. Without a rectangle the citation applies to the whole page.

### Worked example

Let the pointer fall at screen coordinates `(px,py)`. Read the rotated paper's visible bounding rectangle. Subtract its left and top and divide by its width and height. This produces fractions `x,y` measured from the top left. Zoom and panning are already reflected in that rectangle.

| View rotation clockwise | Original horizontal fraction | Original vertical fraction |
|---|---|---|
| 0° | x | y |
| 90° | y | 1 − x |
| 180° | 1 − x | 1 − y |
| 270° | 1 − y | x |

At 90°, a drag from (0.37, 0.12) to (0.48, 0.79) maps to (0.12, 0.63) and (0.79, 0.52). Taking coordinate minima and absolute differences gives an approximate original rectangle (0.12, 0.52, 0.67, 0.11). The gesture works in either direction.

```typescript
// EvidencePane.tsx · inverse rotation
case 90:
  return [y, 1 - x];
```

The API rejects boxes outside the unit square and nonpositive extents. Display multiplies normalized coordinates by the original page box, then rotates the page and overlay together.

> In the browser run, the saved left edge was within 0.02 of the expected 0.12. Reopening after replacement selected the original version and displayed its region.

---

## Preserve history and review state

![Version history](assets/phase_2b/11_versions.png)
*The revised teaching sheet is current. The earlier version remains available.*

Open **Version history**, select a replacement and record a reason. PostgreSQL serializes writes for the case. The next version receives a fresh object key and checksum. Existing evidence references still resolve to the cited version. Exact duplicate content is rejected. Select View v1, then compare it with v2.

### Archive and restore

Use Archive in the library and supply a reason. The catalogue hides archived entries by default. The active preparation count fell from four to three in the demonstration. Include archived records and restore to return it to four. Restore checks capacity again.

A document revision guards metadata edits. On HTTP 409, reload and review the current record before retrying. No action in this flow erases a source or rewrites an old citation.

---

## Verify integrity before future use

Select a version and choose **Verify integrity**. The server reads from private storage, recomputes SHA-256, records the outcome and time, and appends an audit event. The recorded source digest stays fixed. Inspect the case library for the distribution across all versions.

| Result | Interpretation and response |
|---|---|
| UNVERIFIED | No recorded manual check. Request verification. |
| VERIFIED | Bytes matched at the recorded instant. Inspect the content separately. |
| MISSING | The key no longer resolves to a file. Run reconciliation. |
| CHECKSUM_MISMATCH | Preserve the changed bytes and inspect the trusted backup. |
| UNREADABLE | Check access or local disk health. Retry after recovery. |

### The eligibility contract

`core/contracts/ocr_input.py` defines a frozen Pydantic model with extra fields forbidden. It carries the case, document, version, opaque source reference, page, MIME type, optional dimensions, checksum, integrity, eligibility, reason and optional language hint.

An eligibility request checks page bounds and rehashes an already verified source. The version must be current, active, validated and intact. A historical, archived, altered or missing version cannot proceed. The API returns a reason such as `Historical version`.

<div class="flow"><b>Active source</b>→<b>Validation</b>→<b>Hash match</b>→<b>Ready for OCR</b></div>

“Ready for OCR” is an input decision. No job runs. No owner labels, expected discrepancies, extraction targets or manual observation text enter the contract. An unchanged digest cannot establish document authenticity.

---

## Recover incomplete file writes

`core/db/evidence_storage.py` gives each operation a random ID. Under the private root a JSON journal records its target, digest and start time. The provider creates a separate .part file exclusively and verifies its bytes before publication.

```python
# publish(stage, final)
final.parent.mkdir(parents=True, exist_ok=True)
os.link(stage, final)
stage.unlink()
```

On the same NTFS volume the link makes a complete object visible in one operation and fails if the destination exists. A successful commit retires the journal. A rollback checks for committed references and a digest match before removing a newly created object. Uncertain outcomes retain evidence for inspection.

### Operator procedure

```powershell
.\scripts\reconcile-evidence.ps1
# Only after inspecting the report
.\scripts\reconcile-evidence.ps1 -Repair
.\scripts\reconcile-evidence.ps1
```

The default is a dry run. A database advisory lock coordinates the scan with upload operations. Inspect missing, unreferenced, incomplete, stale, mismatch and repairable entries. A repair requires an aged operation (ten minutes by default), matching journal and version identity, and intact staged or final bytes. Repeat the dry run to see current state.

If a final object exists without a committed row, preserve it for human inspection. Unknown files stay in place. Neither age nor filename alone authorizes deletion. A mismatch blocks replacement. The temporary test reduced the age threshold to zero, recovered missing bytes and proved the second repair did nothing.

---

## Back up a consistent evidence set

A PostgreSQL dump describes object keys. Reopening the evidence also requires the bytes for every historical version. The backup script creates a new directory under `%LOCALAPPDATA%\BhoomiSetu\evidence-backups`.

<div class="flow"><b>Read snapshot</b>→<b>Dump public schema</b>→<b>Copy versions</b>→<b>Verify inventory</b></div>

The transaction uses repeatable read and exports its snapshot for pg_dump. The inventory and dump share the same visibility boundary. New commits cannot add files to that inventory. Immutable versions remain available while copying. A missing file or mismatched digest fails the operation.

```powershell
.\scripts\backup-evidence.ps1
$id = Read-Host "Backup ID printed above"
.\scripts\verify-evidence-backup.ps1 -BackupId $id
.\scripts\restore-evidence.ps1 -BackupId $id
```

The manifest records UTC time, schema `phase2b/1`, migration, selected counts, version identities, keys, SHA-256 values, reference inventory and dump digest. A sidecar checks the manifest. Only referenced objects are copied. Configuration and unfinished staging files are excluded.

### Restore drill

Use a trusted local set. The restore creates a new disposable loopback database and separate directory under `restored-evidence`. It compares restored inventories, case and page associations and checksums, then drops only that disposable database. Files remain separate. There is no live database replacement.

Hashes detect damage. An attacker able to replace an entire archive and its checksum could substitute both. Restrict local access and keep a trusted copy.

---

## API guide · intake and catalogue

All paths use `/api/v1`. Here `C` means `/cases/{case_id}` and `D` means `C/documents/{document_id}`. Use the local Swagger page to inspect request schemas.

| Method and path | Contract |
|---|---|
| GET `C/batches` | Capacity, byte limit and recent persisted batches. |
| POST `C/batches` | UUID and ordered items with UUID, name, category, byte size and SHA-256. |
| GET `C/batches/{b}` | Item states, counts and completion marker. |
| POST `C/batches/{b}/items/{i}` | Multipart file. Retry the same identity and bytes. Read the returned item status even on HTTP 200. |
| POST `C/batches/{b}/cancel` | Cancel queued items, optionally targeted by item_id. |
| GET `/documents` | Paginated operational list. Optional case_id selects a single permitted case. |
| GET or POST `C/documents` | Existing case list and single file upload. |
| GET or PATCH `D` | Read metadata or send revision and action with edit, archive or restore fields. |

### Filter example

```text
GET /api/v1/documents?search=Survey&mime=application%2Fpdf&page=1
```

Use `page_size` from 1 to 200. Optional fields include `case_number`, `state`, `category`, `group`, `uploaded`, `review`, `integrity` and `archived`. Omit blank dates. Sort by newest, oldest or filename. A 409 indicates a conflict. Inspect the error envelope and latest state before retrying.

---

## API guide · exact evidence

Let `V` denote `D/versions/{version_id}`. A version UUID identifies immutable content. A version number such as 2 is local to a document.

| Method and path | Response or operation |
|---|---|
| GET or POST `D/versions` | History, or multipart file with replacement reason. |
| GET `D/preview` | Select version_number and page. Optional thumbnail. |
| POST `V/verify` | Persist manual hash check and outcome. |
| GET `V/eligibility` | Typed decision for the specified page, default 1. |
| GET `C/integrity` | Case summary by result. |
| GET `C/comparison` | Supply left and right version UUIDs. Both must belong to this case. |
| GET or POST `C/observations` | Read a page of observations or save a human entry with two exact sources. |

### Observation payload guide

Supply a fresh UUID, title, description, category, review_status and two objects named left and right. For example, a `measurement_difference` can cite a PDF page on one side and an image rectangle on the other. Each requires document_id, version_id and a one-based page. Region is optional.

```json
{"x":0.12,"y":0.52,"width":0.67,"height":0.11}
```

The same observation ID with different content is a conflict. Cross-case requests fail. Research-disabled access is restricted. A database outage must be resolved before writes continue. Keep local paths and credentials out of reports.

---

## Run the demonstration safely

From the project root, confirm the current revision and start the app only if stopped. Use `http://127.0.0.1:5173` for the UI and `http://127.0.0.1:8000/docs` for Swagger.

```powershell
$env:PYTHONPATH = ".;apps\api"
.\.venv\Scripts\python.exe -m alembic current
.\scripts\start-dev.ps1
```

### Repeatable classroom sequence

Run `.\.venv\Scripts\python.exe -m scripts.browser_phase2b` for a visible demonstration with synthetic fixtures on ports 5177 and 8127. It uses a temporary schema and storage. It refreshes the screenshot collection. Keep any required earlier captures separately.

1. Create the fictional corridor case. Drop or select the five items, classify, review and submit. Explain each result.
2. Recover a failed item through Recent batches. Search the library for Survey. Inspect its second page beside the register.
3. Rotate, draw, return upright and save the observation. Add a revised register. Reopen the original sources and inspect the earlier version.
4. Check integrity, archive and restore. Open a five-file sandbox and show the unchanged global operational count.

### Troubleshooting

**Blank preview** · Check the exact version and page, then verify integrity. Preserve suspect files. **Retry unavailable** · Reselect matching bytes or start a corrected submission for a rejected format. **Database unavailable** · Check the project PostgreSQL listener on 5433, API health and Alembic status. Avoid resetting the cluster. **Capacity exceeded** · Review active records and archive only with an appropriate reason.

---

## Verification record

**23 December 2026** · Disposable test schemas, private temporary files and local Chrome. The normal development database remained at zero investigations and zero operational documents.

| Check | Result |
|---|---|
| Combined pytest | 57 passed in 69.48 seconds, 0 failed, 0 skipped. Includes 35 PostgreSQL tests. |
| Focused Phase 2B | 7 passed, included above. Two cases, four versions and two references survived disposable restore. A damaged copy failed verification. |
| Frontend | 19 Vitest tests across four files, 0 failed, 0 skipped. TypeScript and Vite build passed. |
| Static and database | Ruff and pip check passed. One migration head and no new upgrade operations. Local dry run empty. |
| Original data | 25 of 25 matched each manifest. Sandbox access gated. |
| Four-size workflow | 1440×900, 1366×768, 768×1024 and 390×844 passed. Full desktop flow plus responsive checks. |

The earlier combined collection missed module-local fixtures. Shared function-scoped fixtures now create fresh schemas and storage. The earlier preview abort during navigation did not recur in the clean workflow. A separate 650 ms latency run deliberately superseded three previews. Chrome reported zero cancellations and zero unexpected errors.

```powershell
$env:PYTHONPATH = ".;apps\api"
.\.venv\Scripts\python -m scripts.verify_phase2a
.\.venv\Scripts\python -m scripts.browser_preview
.\.venv\Scripts\python -m ruff check .
Push-Location apps\web
npm.cmd test
npm.cmd run build
Pop-Location
```

The shared runner retains its historical name and collects all phases. The build includes type checking. The application ledger recorded USD 0. No live AWS billing check occurred.

---

## Viva · intake and inspection

**1. Why is a batch useful?** It preserves the investigator’s selection and the result of each transfer across refreshes.

**2. Why separate file transactions?** A corrupt fifth file cannot roll back four earlier successful commits.

**3. What happens if a successful response is lost?** Repeating the stable item ID returns the stored outcome. Check recent batches first.

**4. Why hash at both ends?** The browser can recognize a reselected file. Independent server hashing checks what actually arrived.

**5. Does the MIME header establish file type?** No. The service also checks extension, signature, decoding and document limits.

**6. Why two workers?** They bound simultaneous requests and limit memory pressure while allowing transfer overlap.

**7. Why use a case lock?** Two submissions could otherwise see the same free slot. The second writer must observe the first commit.

**8. Why keep duplicate checks within a case?** A file may be relevant in unrelated cases. A response should reveal no information about other cases.

**9. How does a PDF preview preserve evidence?** Local rendering produces a page image for display. The stored PDF and recorded checksum remain unchanged.

**10. Can a zoomed selection survive another screen size?** Yes. Its stored fractions refer to the original page. The display scales the overlay with the page.

> A useful live answer to question 10 is to reopen the same region at mobile width after rotating it back to the original orientation.

---

## Viva · provenance and recovery

**11. Why cite a version as well as a document?** The current file may change. The version identifies the bytes available to the original reviewer.

**12. Can a region be absent?** Yes. Page-level evidence preserves an honest reference when a precise rectangle is unavailable.

**13. Why store an actor classification?** It identifies the source as a human entry and keeps it distinct from any future model output.

**14. What does a matching digest establish?** The inspected bytes match the recorded digest. Legal meaning and authority require separate review.

**15. What happens during archival?** Active preparation counts change. History, bytes and references remain available.

**16. Why use an operation journal?** A process can stop after disk publication but before database commit. A durable record makes that gap inspectable.

**17. When is automatic repair safe here?** A stale journal, committed reference and matching intact bytes agree, with no conflicting destination.

**18. Why export a PostgreSQL snapshot?** It gives the inventory query and dump the same view while later writes continue.

**19. How do we verify a restore?** Compare case associations, version identities, references and hashes in a new database with separate files. Introduce damage only in a disposable copy.

**20. Why exclude expected answers from the future input?** Leaking annotations would invalidate evaluation. The contract contains source identity and technical eligibility only.

### Review boundary

This checkpoint supports local human inspection. Authentication, off-machine disaster recovery, OCR and model evaluation require separate design and authorization. Phase 2C remains unstarted.


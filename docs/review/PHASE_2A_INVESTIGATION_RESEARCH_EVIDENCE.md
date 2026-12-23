# Preparing evidence for a land investigation

**BhoomiSetu AI · Research prototype · Phase 2A**

Yash Agarwal  
SRM Institute of Science and Technology  
Kattankulathur Campus, Chennai

![Dashboard](../handbooks/assets/phase_2a/12_dashboard.png)
*Figure 1. The dashboard during a controlled exercise with one fictional investigation.*

### Research objective

Can an investigator assemble heterogeneous land records, preserve each submitted version and identify gaps before handing evidence to a reviewer?

This study tests how a domain-specialized multi-agent framework can preserve a stable case reference, a known document version and a traceable history.

> Review 1 · 9 January 2027. This phase tests software behavior only.

---

## 01   A hypothetical highway corridor

Imagine a proposed widening across two fictional plots in Tamil Nadu. A reviewer receives a survey sketch first and needs to know which records are still outstanding. The proposed project, identifiers and uploaded teaching PDF are fictional.

![Parcel entry](../handbooks/assets/phase_2a/02_parcels.png)
*Figure 2. A single investigation records plots 18/A and 18/B separately.*

### Investigation workflow

<div class="flow"><b>Define scope</b> → <b>Register plots</b> → <b>Collect files</b> → <b>Review gaps</b></div>

A draft can exist while evidence is incomplete. The investigator can add observations or request a document, then record when the request has been addressed. The evidence remains available for manual comparison.

> The example does not describe an actual acquisition, property owner, notice, entitlement or legal requirement.

---

## 02   Turn a question into a case

The creation form records why the investigator is collecting evidence. The investigator first enters purpose, type and priority, then records jurisdiction and parcel references. A review step exposes omissions before saving.

![Review and create](../handbooks/assets/phase_2a/03_review.png)
*Figure 3. The review step retains the stated purpose, location and both parcel identifiers.*

### A durable reference

PostgreSQL assigned **BS-2026-000001** inside an empty test schema. Refreshing the browser returned the same record. The reference belongs to this test run. It is independent of the numbering in the development database.

### Why repeatability matters

A repeated creation request with the same details and request key reopens the existing record. A changed payload under the same key is rejected. Concurrent allocation and conflicting edits were exercised with real database transactions.

---

## 03   Manage the investigation

The workspace joins location, priority and the current document checklist under one reference. The investigator can switch between overview, documents, notes and activity without re-entering case details.

![Workspace](../handbooks/assets/phase_2a/07_workspace.png)
*Figure 4. The fictional corridor after a survey record was added. Two evidence categories remain missing.*

### A transparent preparation measure

The checklist covers title, purpose, jurisdiction, a parcel reference, document presence, file validation, expected category coverage and open requests. Each applicable item carries equal weight.

**7 of 8 checks passed.** The displayed 88% is 87.5% rounded to the nearest whole percent. Ownership record and sale deed were both absent. Together they leave the single category-coverage check pending.

> These research expectations can be changed by investigation type. The percentage carries no legal meaning and measures no AI performance.

---

## 04   Preserve a submitted record

Each upload is checked locally. The service compares filename, stated format, file signature and readable content. It rejects empty files, encrypted PDFs and invalid or oversized submissions.

![Document ingestion](../handbooks/assets/phase_2a/05_upload.png)
*Figure 5. The teaching document is recorded with its type, byte count, version and SHA-256 digest.*

### Follow a version back to its bytes

A logical document can have several versions. New bytes receive a new private storage key. Earlier versions remain available. Before preview, the application recomputes the digest and compares it with the recorded value.

The browser receives an image of a PDF page. The original PDF remains stored separately. The prototype performs no optical character recognition or automatic interpretation.

> The digest supports a later integrity comparison. Identifying the issuing authority and assessing authenticity still require additional evidence and human review.

---

## 05   Test an error before relying on the record

The same PDF was submitted twice to the same investigation. The second request returned HTTP 409. The existing document stayed available and the duplicate did not increase the document count.

![Duplicate rejected](../handbooks/assets/phase_2a/06_duplicate.png)
*Figure 6. The interface explains why identical content cannot be registered a second time in this case.*

### Three additional safeguards

- **Case boundaries.** A request for a document using another case identifier returned 404.
- **Concurrent edits.** A second editor changed the priority. The older editor received a conflict and could reload the new record.
- **Loss of service.** An isolated API connection was pointed at a closed local port. Reads and writes returned 503. Restoring the connection allowed the investigator to retry.

These exercises test predictable failure handling without stopping the normal development database.

---

## 06   Keep the history available for review

A case may change after the first submission. Investigators can review the sequence of events, including the initial registration, edits, notes, status changes and file submissions.

![Activity](../handbooks/assets/phase_2a/08_activity.png)
*Figure 7. The timeline retrieves recorded events for this case from PostgreSQL.*

### What the test established

The case and its audit entry commit together. A simulated failure at commit left the original case version and event count unchanged. The new file was removed. A separate test preserved a pre-existing file during a failed write.

Archive and restoration were demonstrated in the browser. Archival retains the reason and history. Restoring a case returns it to a supported preparation state.

> This prototype records a local development actor. A deployed review system would need authenticated identities, access controls and an independently assessed retention policy.

---

## 07   Separate research from operations

The approved collection contains 25 synthetic PNGs across five fictional cases. The investigator deliberately selected Tamil Nadu in Dataset Explorer and created a **Synthetic Research Case**.

![Synthetic replay](../handbooks/assets/phase_2a/15_sandbox.png)
*Figure 8. Five records were associated with the replay of CASE-TN-001 from dataset version 1.0.0.*

### Control for evaluation leakage

The import retained each source identifier and digest. Browser checks compared all five identifier–digest pairs with the approved manifest. The import omits annotation notes, candidate discrepancies, expected owners and evaluation answers.

The operational investigation count stayed at one in the test session. All 25 original PNGs matched both manifests after verification. The normal development database contained no exercise cases.

> No ground-truth annotations have human verification yet. The collection supports demonstrations and engineering checks. It cannot presently substantiate a model accuracy claim.

---

## 08   Verification and research significance

**23 December 2026 · Local execution on Windows and PostgreSQL 16.11**

| Evidence | Observed result |
|---|---|
| Backend regression suite | 50 passed, including 28 integration tests |
| React component tests | 13 passed across three test files |
| Static checks and production build | Ruff, TypeScript and Vite passed |
| Database consistency | Both databases at revision `36a0bb7501d3` with no schema drift detected |
| Visible Chrome acceptance | Creation through recovery and synthetic replay passed. Ten routes checked at four widths. |
| Viewports | 1440 × 900, 1366 × 768, 768 × 1024 and 390 × 844 |
| Browser diagnostics | No unexpected console errors, failed requests or page-width overflow. Two deliberate conflicts and one outage response were observed. |

### What this contributes

A reviewer can reproduce a case from identified inputs, check whether a file has changed, and inspect why the preparation checklist is incomplete. Those controls help future researchers distinguish missing input, changed evidence and eventual model errors.

### Limitations and next milestones

The scenario is synthetic and the tests cover local software behavior. No extraction, entity resolution, knowledge graph, automated legal decision or model benchmark was performed. Power loss between file storage and database commit remains a recovery risk.

Phase 2B is proposed for advanced document organization and batch review. Human annotation review remains pending. Later research can evaluate multilingual extraction and evidence tracing after appropriate approval.

> Reproduction sources include the Phase 2A handbook, automated tests and 20 browser captures. Application-recorded cloud spend was USD 0.00. Account-wide billing was outside this study.

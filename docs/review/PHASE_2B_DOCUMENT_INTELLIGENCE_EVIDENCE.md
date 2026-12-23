# Can a reviewer retrace the evidence?

**BhoomiSetu AI · Document management and visual comparison**  
Yash Agarwal · SRM Institute of Science and Technology  
Kattankulathur Campus, Chennai · 23 December 2026

![Document Library](../handbooks/assets/phase_2b/05_library.png)
*The teaching case contains four distinct documents after intake and recovery.*

### Research question

A replacement file can change the text a reviewer sees. How can another investigator return to the pages that prompted the original observation? This prototype links each human observation to two exact document versions and preserves their original bytes.

> Phase 2B tests traceability, repeatability and recovery with synthetic records. Automated interpretation and legal verification are outside this experiment.

---

## A fictional highway widening

The teaching case concerns corridor F-04 in Tamil Nadu. A reviewer receives a parcel register, a survey annexure and a receipt, plus two questionable files. All material was generated for the exercise. No actual acquisition or ownership claim is represented.

![Fictional register](../handbooks/assets/phase_2b/07_image.png)
*The initial register identifies parcel 18/A and gives its area as 0.84 ha.*

### A question worth preserving

The second page of the survey annexure gives 0.82 ha. The difference is 0.02 ha. The exercise asks the investigator to record the two readings and request clarification. A difference alone cannot identify its cause or establish which source should prevail.

---

## Five inputs, separate outcomes

<div class="flow"><b>Review files</b>→<b>Register batch</b>→<b>Check each file</b>→<b>Commit result</b></div>

![Queue](../handbooks/assets/phase_2b/02_review.png)
*The investigator chooses record categories and can correct them before sending.*

The browser sends up to two files simultaneously. Each item has a stable identifier. The local service checks its received bytes, format, readability, checksum and available capacity. A successful transaction records the version and audit event. Failed siblings cannot undo that result.

### Controlled conditions

The default case allows 25 active documents and each file may contain up to 15 MiB. PNG, JPEG and PDF are supported. Classification is supplied by the investigator. No file leaves the local application for processing.

---

## A failed item does not erase success

![Partial batch](../handbooks/assets/phase_2b/03_partial.png)
*The five-file queue after validation. Copy.png and Damaged.png have distinct reasons.*

| Observed outcome | Count | Explanation |
|---|---|---|
| Accepted | 3 | The register, annexure and receipt were stored. |
| Duplicate | 1 | The same case already contained matching bytes. |
| Rejected | 1 | A purported PNG lacked the required signature. |

### A separate interruption experiment

A temporary storage failure was introduced for a sixth item, a sketch. After refresh the browser retrieved the batch state. The investigator reselected the original file and retried. Four unique documents were then present. No accepted sibling needed another upload.

---

## Inspect the exact page

![Second page](../handbooks/assets/phase_2b/08_pdf.png)
*Survey.pdf, page 2 of 2. The highlighted row in the teaching sheet reads 0.82 ha.*

The reviewer can pan, zoom, rotate and switch between pages. PDF pages are rendered locally on demand. The original remains in private storage. Display changes affect the view only.

### Why page identity matters

A reference to the entire PDF would require a reviewer to find the measurement again. The application records the document version and the exact page. A reviewer can also identify a smaller region when it adds precision.

> A two-page PDF and a separate image were used in the live exercise. Both could be inspected without extracting any text automatically.

---

## Compare two sources side by side

![Comparison](../handbooks/assets/phase_2b/09_comparison.png)
*Left, survey annexure page 2. Right, parcel register page 1 with the investigator's region.*

| Cited source | Human reading | Scope |
|---|---|---|
| Survey annexure, v1 | 0.82 ha | Page 2 |
| Parcel register, v1 | 0.84 ha | Page 1, selected row |

Each pane keeps its own page and version. Linked zoom helps a reviewer examine both at the same scale. Swap reverses the two views. A phone stacks the panes for legibility.

The test drew a box while the register was rotated clockwise and then returned it upright. The stored position refers to the source page, so the same row can be revisited at another display size.

---

## Record the human observation

![Observation](../handbooks/assets/phase_2b/10_observation.png)
*The investigator identifies a measurement difference and requests clarification.*

<div class="flow"><b>Reviewer text</b>→<b>Two citations</b>→<b>Version and page</b>→<b>Original bytes</b></div>

Each citation carries the source checksum and exact version. The optional rectangle stores fractions of page width and height measured from the original top left. Page-only references remain available where a box would imply unwarranted precision.

### Reproducible review

The application saved the observation and recorded an activity event. A subsequent request retrieved both references. The record identifies the actor as human. Its review state cannot turn the note into an automated finding or a legal conclusion.

---

## What survives a replacement?

![Version history](../handbooks/assets/phase_2b/11_versions.png)
*The replacement reason and both versions remain visible in the history.*

A revised teaching register became version 2. Reopening the saved observation still selected version 1 and restored the marked area. Manual verification recomputed a SHA-256 digest for the selected version. A mismatch or missing file makes the affected evidence ineligible for future processing.

### A different test of preservation

Archiving the revised register reduced the active document count from four to three. Restoration returned it to four. The original version remained available. A matching checksum supports a statement about unchanged bytes. It cannot determine the authority or accuracy of a land record.

---

## Recovery and measured results

<div class="flow"><b>Database snapshot</b>→<b>Version files</b>→<b>Hash inventory</b>→<b>Isolated restore</b></div>

A database snapshot and its referenced files were copied together. A disposable restore reproduced two cases, four document versions, one observation and two source references. Deliberate damage to a separate test copy caused verification to fail as intended.

A second experiment removed a temporary final file while retaining a matching staged copy. A dry run located the repair. The repair restored the original bytes, left an unknown file intact and made no further changes on repetition.

| Verification | Measured result |
|---|---|
| Backend regression | 57 passed, including 35 PostgreSQL tests |
| Frontend regression | 19 passed across four test files |
| Failure and skip totals | 0 failures and 0 skips in both final suites |
| Browser layout | 1440×900, 1366×768, 768×1024 and 390×844 passed |
| Source preservation | 25 of 25 approved originals matched both manifests |
| Research separation | Five sandbox files left the operational library at four documents |

### Scope of the result

The complete workflow ran in desktop Chrome with layout and source reopening checks at four sizes. A focused desktop and phone test then introduced 650 ms latency. Three previews were superseded without unexpected errors. These results describe tested software behaviour. No recognition accuracy was measured.

---

## Contribution and next experiment

The contribution is a repeatable way to examine a human observation against the source material available when it was made. The exercise combines independent file acceptance, precise citations, version history and tested recovery in one local workflow.

![Integrity state](../handbooks/assets/phase_2b/12_integrity.png)
*Ready for OCR identifies an eligible input. No recognition job has run.*

### Limits and future evaluation

This is a single-operator prototype with synthetic records. It has no validated ground-truth results or authenticated reviewer identities. Independent reviewers could later test whether they can locate the same measurement on the cited pages and record the time required.

Any future OCR experiment must receive only authorized source metadata and verified bytes. Expected answers must remain separate from processing. No cloud service or model was used in this demonstration.


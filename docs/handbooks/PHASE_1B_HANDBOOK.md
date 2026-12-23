# BhoomiSetu AI — Phase 1B Technical & Academic Handbook

**Document Version:** `v1.0`  
**Phase Identifier:** `Phase 1B — Dataset Engineering, Ground Truth, Research Benchmarks & Dataset Explorer`  
**Completion Date:** `22 December 2026`  
**Project Owner:** Yash Agarwal (`ya1675@srmist.edu.in`), SRM Institute of Science and Technology, Kattankulathur Campus  
**Cloud Expenditure:** **`$0.00`** (`AWS_EXECUTION_ENABLED=false`; zero AWS resources created)

---

## 1. Objectives & Scope
Phase 1B transforms the 25 guide-approved synthetic PNG land records (`BS/DATASET/`) into a **structured, versioned, checksum-verified, leakage-isolated, research-ready dataset** with:
- Canonical `v1.0.0` manifest & case registry (preserving `v0.1.0` untouched) + exported Pydantic JSON Schemas
- Complete annotation scaffolds (`25/25`) & discrepancy taxonomy (`D01`–`D15`, `9` `REQUIRES_REVIEW` candidates)
- Reusable null-safe `EvidenceReference` provenance contract
- Multilingual Indic/English text, Indian number, date, survey-ID, and **Decimal** land-measurement normalization
- Non-destructive dataset integrity validation engine & cached WEBP thumbnails
- Deterministic case-level evaluation splits (`holdout_3_2`, `LOCO`, `LOSO`) disclosing non-blind status
- Versioned FastAPI dataset & research-mode-isolated endpoints
- Functional React **Dataset Explorer**, **Annotation Review**, and **Dataset Integrity** UI pages
- Technical handbook (`.md`/`.pdf`) + 6-page faculty-facing Research Evidence PDF

**Truthfulness Notice:** Annotation *infrastructure* is 100% complete (`25/25` scaffolds); **human field-level verification (`HUMAN_VERIFIED`) stands at `0 / 25`**. Zero models were trained or evaluated, and zero metrics were fabricated.

## 2. Dataset Architecture & Strict Preservation
All **25 original PNGs** stay untouched inside `BS/DATASET/` (**`25 / 25` SHA-256 verified both BEFORE and AFTER Phase 1B**). Derived artifacts live separately:
- `datasets/manifests/` — `dataset_manifest.json` (`v0.1.0`, preserved), `dataset_manifest_v1.0.0.json`, `case_registry_v1.0.0.json`
- `datasets/schemas/` — 5 machine-readable JSON Schemas exported from Pydantic
- `datasets/annotations/documents/` — 25 document annotation scaffolds (`REQUIRES_REVIEW`) + `history/` on draft edits
- `datasets/annotations/discrepancies/` — `discrepancy_candidates.json` (`D01`–`D15` taxonomy + `9` candidates)
- `datasets/ground_truth/cases/` — 5 isolated case ground-truth scaffolds (never read by public APIs)
- `datasets/splits/` — `evaluation_splits_v1.0.0.json`
- `datasets/thumbnails/` — 25 cached WEBP thumbnails (`max_width=380`)
- `datasets/reports/` — `dataset_summary.json`, `integrity_report.json`, `annotation_coverage.json`, `validation_summary.md`
- `eval/reports/` — `metric_specs_placeholder.json` (all `measured_value: null`)

## 3. Measured Dataset Distributions (`v1.0.0`)
- **Total Documents:** `25` (`5` cases × `5` docs) · **States:** Tamil Nadu (`5`), Karnataka (`5`), Maharashtra (`5`), Telangana (`5`), West Bengal (`5`)
- **Document Categories (`14` unique):** `ownership_record` (`5`), `mutation_record` (`5`), `sale_deed` (`3`), `survey_record` (`2`), `dispute_record` (`1`), `tax_assessment_record` (`1`), `property_register_extract` (`1`), `account_extract` (`1`), `property_card` (`1`), `pattadar_passbook` (`1`), `pahani_record` (`1`), `settlement_record` (`1`), `certified_land_record` (`1`), `tax_receipt` (`1`)
- **Languages / Scripts (multi-label per doc):** English / Latin (`22`), Kannada (`5`), Marathi / Devanagari (`5`), Telugu (`5`), Bengali (`5`), Tamil (`4`)
- **Annotation Status:** Scaffolds `25/25`, `REQUIRES_REVIEW` `25`, `HUMAN_VERIFIED` `0`
- **Candidate Discrepancies:** `9` (`D04`×5, `D11`×2, `D12`×1, `D08`×1), Confirmed: `0`
- **Evidence References:** `25` document-level summary refs (`0` bounding boxes — null-safe, zero fabricated coordinates)

## 4. Key Engineering Concepts Explained
- **Ground Truth vs. Machine-Proposed:** Machine/seed annotations are hypotheses requiring human sign-off. Our Pydantic validator strictly blocks `HUMAN_VERIFIED` unless explicit `reviewer` and `reviewed_at` are provided.
- **Data Leakage Prevention:** Ground-truth files live in `datasets/ground_truth/`, public `/api/v1/datasets/*` endpoints strip `notes` and `relative_path`, and `/api/v1/research/*` endpoints return `403 Forbidden` unless `RESEARCH_MODE_ENABLED=true` (prohibited in `production`).
- **Decimal Land Measurement Normalization:** Uses Python `Decimal` (`ROUND_HALF_UP`) to avoid binary float errors on exact conversions (`sq.m.`, `sq.ft.`, `acres`, `hectares`, `cents`, `ares`). Jurisdiction-dependent units (`bigha`, `katha`, `guntha`, etc.) return `ambiguous_regional_unit` unless explicit validated `regional_overrides` are passed.
- **Case-Level Evaluation Splits:** Keeps all 5 documents of a case strictly together. Discloses honestly that `leave_one_case_out` and `leave_one_state_out` are **equivalent** on `v1.0.0` (1 case/state) and that all 5 cases are **`NOT_BLIND_PREVIOUSLY_INSPECTED`**.

## 5. Backend API Reference (Phase 1B Additions)
| Method | Endpoint | Isolation | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/datasets/summary` | Public (no GT) | Version, totals, distributions, integrity status |
| `GET` | `/api/v1/datasets/documents` | Public (no GT) | Paginated filter by `state`, `case_id`, `document_type`, `language`, `search` |
| `GET` | `/api/v1/datasets/documents/{id}` | Public (no GT) | Single doc metadata + preview/thumbnail URLs |
| `GET` | `/api/v1/datasets/documents/{id}/preview` | Public (manifest-only) | Stream original PNG read-only |
| `GET` | `/api/v1/datasets/documents/{id}/thumbnail` | Public | Stream cached WEBP thumbnail |
| `GET` | `/api/v1/datasets/cases` & `/{case_id}` | Public (no GT) | Fictional case registry & 5 linked documents |
| `GET` / `POST` | `/api/v1/datasets/integrity` & `/revalidate` | Public | Latest integrity report & non-destructive revalidation |
| `GET` | `/api/v1/research/annotations/summary` | Research Mode (`403` off) | Annotation coverage counts |
| `GET` | `/api/v1/research/annotations/{id}` | Research Mode (`403` off) | Document annotation + evidence refs |
| `POST` | `/api/v1/research/annotations/{id}/review` | Research Mode (`403` off) | Atomic versioned draft save (`history/` backup) |
| `GET` | `/api/v1/research/discrepancies` | Research Mode (`403` off) | Discrepancy taxonomy + `9` candidate records |

## 6. Automated & Live Browser Verification Summary
- **`pytest`:** `22 passed in 2.11s` (Phase 1A regressions + discovery, integrity corruption/missing on temp copies, Unicode/Indic digits/Indian numbers/dates/Decimal area conversions, annotation & bbox validators, split equivalence, public-vs-research `403` isolation)
- **`ruff check`:** `All checks passed!` (`0` errors)
- **Frontend `tsc --noEmit`:** `0` errors · **`vitest`:** `8 passed` (`2` test files) · **`vite build`:** clean (`238.35 kB` JS)
- **Live Browser (`1440×900`, `1366×768`, `768×1024`, `390×844`):** `0` horizontal overflow, `0` console errors, `0` HTTP `>=400`, `25/25` thumbnails, WB filter, Table/Grid toggle, search & Reset, split Document Viewer zoom (`125%`) + Next-in-case, Annotation Review (`DOC-MH-003` null-safe evidence traceability + `DISC-MH-002`), Integrity `Run Revalidation`, and Phase 1A Dashboard regression ALL PASS.
- **Post-Phase-1B Checksums:** **`25 / 25` exact SHA-256 matches**.

## 7. Viva & Technical Interview Q&A (20 Questions)
1. **Why preserve `dataset_manifest.json` (`v0.1.0`) alongside `v1.0.0`?** Backward-compatible versioning preserves audit history and prevents breaking earlier references while adding rich typed metadata.
2. **Why not move `BS/DATASET/WB/` into `WB/1/`?** Original files are immutable; dynamic `rglob("*")` discovery cleanly handles arbitrary folder depths without touching approved originals.
3. **Why is `HUMAN_VERIFIED` `0/25` even though the guide approved the 25 PNGs?** Guide approval covers the *synthetic source images*, not every derived field-level transcription or discrepancy label.
4. **How do you prevent an AI agent from approving its own annotations?** Pydantic `FieldAnnotation` raises `ValidationError` if `HUMAN_VERIFIED` lacks explicit `reviewer` and `reviewed_at` (and the API returns `422`).
5. **What is the difference between a technical integrity error and an intentional discrepancy?** A corrupted PNG or SHA-256 drift is a *technical error*; a planted `2.40 vs 2.25 Acres` mismatch is an *evaluation case*.
6. **Why use `Decimal` instead of `float` for land area conversions?** Binary floating-point introduces rounding artifacts (e.g., `0.1 + 0.2 != 0.3`); `Decimal` with `ROUND_HALF_UP` guarantees exact financial/legal-grade precision.
7. **Why refuse to convert `bigha` or `guntha` globally?** Those regional Indian units vary across states/districts; converting them without a validated jurisdiction override silently fabricates data.
8. **Why keep `bounding_box=null` instead of guessing coordinates?** Fabricated highlights mislead reviewers; null-safe provenance honestly displays document- and field-level links until real OCR/human boxes exist.
9. **How do you stop ground-truth leakage into runtime inference?** Physical separation (`datasets/ground_truth/`), stripping `notes`/`relative_path` from public APIs, `RESEARCH_MODE_ENABLED=false` guard (`403`), and blocking it in `production`.
10. **Why never split documents of the same case across train/test?** All 5 documents share names, survey numbers, and locality — splitting them leaks answers and inflates accuracy artificially.
11. **Why are `leave_one_case_out` and `leave_one_state_out` equivalent here?** Each of the 5 states currently contains exactly 1 fictional case, so both yield identical 5-fold partitions.
12. **Why mark the dataset `NOT_BLIND_PREVIOUSLY_INSPECTED`?** Because developers already inspected the 5 cases during discovery; true blind evaluation requires newly collected unseen cases in Stage B+.
13. **Why preserve Indic-script strings alongside normalized forms?** Overwriting Tamil/Kannada/Marathi/Telugu/Bengali text with transliterations destroys primary legal/archival evidence.
14. **Why generate cached WEBP thumbnails under `datasets/thumbnails/`?** Prevents downloading 25 full-resolution 2–3 MB PNGs on every Grid View load while keeping original PNGs untouched.
15. **How does `D12` (mutation delay) respect the human-in-the-loop boundary?** Mutation lag is tagged `potential_inconsistency` — never fraud or wrongdoing — because pending revenue entries are often legitimate during disputes.
16. **How do cross-state typo artifacts (`TN-*` in MH, `TG-*` in WB) help research?** They test whether downstream reasoning flags cross-jurisdiction anomalies (`D11`) instead of blindly trusting OCR text.
17. **Why separate `datasets/annotations/history/` on draft saves?** Atomic temp-file write + timestamped backup ensures zero lost edits and full annotation version history.
18. **Why are all `eval/reports/metric_specs_placeholder.json` values `null`?** No model evaluation runs until Phase 6A; reporting fabricated numbers violates research integrity.
19. **How do API preview endpoints prevent arbitrary file reads?** Document IDs resolve strictly through the validated manifest + `candidate.relative_to(root)`; raw paths are never accepted or exposed.
20. **What is the immediate next milestone (Phase 1C)?** Local PostgreSQL setup, canonical SQLAlchemy models, Alembic migrations (including `aws_usage_ledger`), and live DB readiness check.

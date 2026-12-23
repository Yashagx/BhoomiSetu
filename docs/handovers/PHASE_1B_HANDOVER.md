BHOOMISETU AI — PHASE 1B COMPLETION REPORT

Phase: Phase 1B — Dataset Engineering, Ground Truth, Research Benchmarks & Dataset Explorer
Status: VERIFIED (Complete — stopped at Phase 1B checkpoint; human labelling pending)
Completion date: 2026-12-22

1. EXECUTIVE SUMMARY
Transformed the 25 guide-approved synthetic PNG land records into a versioned (v1.0.0), checksum-verified, leakage-isolated, research-ready dataset with canonical Pydantic schemas, 25/25 annotation scaffolds (0 HUMAN_VERIFIED — zero fabricated approvals), 9 candidate discrepancies (D01-D15 taxonomy), reusable null-safe EvidenceReference provenance, Indic/English + Decimal land-area normalization, deterministic case-level evaluation splits, 25 cached WEBP thumbnails, versioned FastAPI dataset & isolated research APIs, and polished React Dataset Explorer, Annotation Review, and Dataset Integrity pages. Cloud expenditure: $0.00. Original PNGs verified 25/25 SHA-256 BEFORE and AFTER Phase 1B.

2. FEATURES IMPLEMENTED
- Canonical dataset manifest v1.0.0 (preserving v0.1.0 untouched), Case Registry v1.0.0, 5 exported JSON Schemas.
- Dynamic depth-agnostic discovery (handles WB flat vs TN/KA/MH/TG nested <State>/1/).
- Non-destructive integrity validation engine + cached WEBP thumbnail generator.
- Multilingual normalization (NFC Unicode, Indic digits -> ASCII, Indian numbers Rs./₹, ambiguous dates, survey IDs, Decimal land-area converter with regional-unit override guard).
- Ground-truth annotation scaffolds (25 docs, 5 isolated case GT files) + discrepancy taxonomy (D01-D15, 9 candidates).
- Case-level evaluation splits (holdout_3_2, leave_one_case_out, leave_one_state_out — equivalence & non-blind disclosed).
- FastAPI public dataset APIs (8 endpoints, zero GT/path leakage) + research-mode-isolated APIs (4 endpoints, 403 when disabled, atomic versioned history saves).
- React Research Workspace: Dataset Explorer (Grid/Table, state pills, search, type/lang filters, split Document Viewer with zoom/fit/fullscreen/prev-next), Annotation Review (evidence traceability + draft editor), Dataset Integrity (live report + Run Revalidation).

3. KEY FILES CREATED / MODIFIED
- core/contracts/{dataset,annotations,evidence}/models.py | core/configuration/settings.py
- pipelines/dataset/{discovery,integrity,normalization,thumbnails}.py | eval/{datasets/splits,metrics/schemas}.py
- scripts/build_dataset_artifacts.py | scripts/start-dev.ps1 | .env.example
- apps/api/app/{services/dataset_repo.py, api/v1/datasets.py, main.py, requirements.txt (pillow)}
- apps/web/src/{types/dataset.ts, services/api.ts, layouts/AppLayout.tsx, App.tsx, pages/{DatasetExplorerPage,AnnotationReviewPage,DatasetIntegrityPage}.tsx, test/ResearchPages.test.tsx}
- tests/unit/test_phase1b_dataset.py | apps/api/tests/test_datasets_api.py
- datasets/{manifests/,schemas/,annotations/,ground_truth/,splits/,thumbnails/,reports/} | eval/reports/metric_specs_placeholder.json
- docs/handbooks/{PHASE_1B_HANDBOOK.md, PHASE_1B_HANDBOOK.pdf} | docs/review/PHASE_1B_DATASET_RESEARCH_EVIDENCE.pdf | docs/handovers/PHASE_1B_HANDOVER.md

4. DATASET INVENTORY & DISTRIBUTIONS (ACTUAL MEASURED)
- Total: 25 synthetic PNG documents | 5 fictional cases | 5 Indian states (5 docs each).
- Document types (14 unique): ownership_record(5), mutation_record(5), sale_deed(3), survey_record(2), dispute_record(1), tax_assessment_record(1), property_register_extract(1), account_extract(1), property_card(1), pattadar_passbook(1), pahani_record(1), settlement_record(1), certified_land_record(1), tax_receipt(1).
- Languages/Scripts (multi-label): en/Latin(22), kn/Kannada(5), mr/Devanagari(5), te/Telugu(5), bn/Bengali(5), ta/Tamil(4).
- Integrity: VALID | 25/25 verified | 0 missing | 0 hash mismatches | 0 corrupted | 0 duplicate IDs/hashes | 0 invalid refs | 0 cross-split dupes.
- Pre & Post Phase 1B SHA-256: 25 / 25 exact matches.

5. GROUND-TRUTH & DISCREPANCY COVERAGE (TRUTHFUL)
- Annotation scaffolds: 25 / 25 (100% infrastructure).
- REQUIRES_REVIEW: 25 | HUMAN_VERIFIED: 0 (infrastructure complete; human verification pending).
- Candidate discrepancies: 9 (D04 x5, D11 x2, D12 x1, D08 x1) | Confirmed: 0.
- Evidence references: 25 summary refs | Verified bounding boxes: 0 (null-safe; zero fabricated coordinates).

6. DATA LEAKAGE PREVENTION & SPLITS
- Physical isolation: datasets/ground_truth/ separate from runtime inference.
- API isolation: public /api/v1/datasets/* omits notes & relative_path; /api/v1/research/* returns 403 when RESEARCH_MODE_ENABLED=false (prohibited in production).
- Splits: holdout_3_2, leave_one_case_out, leave_one_state_out (explicitly notes LOCO==LOSO on 1 case/state and NOT_BLIND_PREVIOUSLY_INSPECTED).

7. TEST & VERIFICATION RESULTS
- pytest: 22 passed in 2.11s (incl. Phase 1A regressions).
- ruff check core adapters pipelines eval apps/api tests: All checks passed (0 errors).
- Frontend tsc --noEmit: 0 errors | vitest run: 8 passed (2 files) | vite build: PASS (238.35 kB JS / 19.18 kB CSS).
- Live Browser (1440x900, 1366x768, 768x1024, 390x844): 0 overflow, 0 console errors, 0 HTTP >=400, 25/25 WEBP thumbnails, WB filter, Table/Grid toggle, search/Reset, Document Viewer zoom (125%) + Next-in-case, Annotation Review (DOC-MH-003 + DISC-MH-002), Integrity Run Revalidation, Dashboard regression ALL PASS.

8. LIVE LOCAL URLS (RUNNING AS DAEMONS)
- Frontend: http://127.0.0.1:5173 (Dataset Explorer: /research/dataset | Review: /research/annotations | Integrity: /research/integrity)
- Backend:  http://127.0.0.1:8000 (Swagger UI: /docs)

9. ISSUES ENCOUNTERED & RESOLVED
- discovery.py depth count included filename (WB=2, TN=3); aligned test expectation.
- parse_indian_number regex failed on 'Rs. ' before space; fixed to r'(?i)\b(?:rs\.?|inr)(?=\s|$|\d)|₹'.
- Ruff auto-fixed 16 minor style/import/UTC warnings to 0 errors.

10. SECURITY, AWS & REMAINING LIMITATIONS
- AWS spend: $0.00 (AWS_EXECUTION_ENABLED=false; $120 cap / $80 reserve untouched; cumulative spend $0.00).
- Limitations: 0/25 fields HUMAN_VERIFIED yet; 25 synthetic docs insufficient for statistical generalization; PostgreSQL & Tesseract not yet installed locally; Phase 0B/0C console checks still deferred.

11. DELIVERABLE PATHS
- Technical Handbook: docs/handbooks/PHASE_1B_HANDBOOK.md & docs/handbooks/PHASE_1B_HANDBOOK.pdf
- Faculty Research Evidence PDF: docs/review/PHASE_1B_DATASET_RESEARCH_EVIDENCE.pdf
- Handover: docs/handovers/PHASE_1B_HANDOVER.md (and docs/PHASE_HANDOVER.md)
- Screenshots: docs/handbooks/assets/phase_1b/ (explorer_grid.png, document_viewer.png, annotation_review.png, integrity_dashboard.png, explorer_mobile.png)

12. RECOMMENDED NEXT PHASE (PHASE 1C) & RESUME INSTRUCTIONS
- Phase 1C: Local PostgreSQL setup, canonical SQLAlchemy ORM models, Alembic migrations (incl. aws_usage_ledger), and live DB readiness probe.
- Resume: Read AGENTS.md, docs/CURRENT_STATE.md, docs/IMPLEMENTATION_STATUS.md, docs/PHASE_HANDOVER.md, docs/NEXT_STEPS.md, docs/aws/AWS_FINANCIAL_POLICY.md, and docs/governance/AUTONOMOUS_DEVELOPMENT_POLICY.md. Stop cleanly at Phase 1B checkpoint until authorized.

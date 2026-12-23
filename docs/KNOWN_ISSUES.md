# Known Issues, Limitations & Technical Debt (`docs/KNOWN_ISSUES.md`)

**Last Updated:** 2026-12-23 (Phase 2B VERIFIED)

## Phase 2B boundaries · 23 December 2026

- The local workflow identifies a human actor without authenticating individual investigators. A review status cannot establish legal validity.
- Browser refresh requires original file reselection. Retries restart a whole file. Cancellation applies to pending items. Each document supports one group label.
- The initial fast-navigation preview cancellation did not recur. The active image guard and keyed previews passed the targeted latency regression. Preserve and investigate any future failures involving a still-selected page.
- Recovery requires a private same-volume storage root supporting hard links. Reconciliation preserves ambiguous files. The backup is a trusted local set with checksums. Restore drills use a separate directory and a disposable database. Live promotion and external backup authentication remain outside scope.
- No OCR, AI inference, cloud processing, automatic discrepancy determination or validated research accuracy is available. The future contract checks technical eligibility only.

| ID | Severity | Area | Description | Status / Mitigation |
| :--- | :--- | :--- | :--- | :--- |
| **ISS-001** | High | AWS Inventory | Direct per-service console inspection (OpenSearch, Secrets Manager, KMS, Backup, EC2/RDS/S3, Bedrock catalog, Billing/Credits breakdown) was not executed under the unrestricted Root session. | `DEFERRED` to Phase 0B; Console Home verified Free Plan / `$200.00` / `18 Jun 2027`. |
| **ISS-002** | High | Local & Cloud OCR | `tesseract` CLI and `pytesseract` are not installed locally. Official AWS docs confirm **Amazon Textract does NOT support Tamil, Kannada, Marathi, Telugu, or Bengali**. | Benchmark local Tesseract/PaddleOCR + Indic packs vs. Bedrock Nova Lite vision in Phase 3A. |
| **ISS-003** | Medium | Local Database | PostgreSQL (`psql`) is not yet installed locally. | **RESOLVED (Phase 1C):** Isolated PostgreSQL `16.11` running on `127.0.0.1:5433` (`bhoomisetu_dev` / `bhoomisetu_test`). |
| **ISS-004** | Medium | Dataset Quirks | Cross-state reference artifacts (`DOC-MH-003` cites `TN-*`; `DOC-WB-003` cites `TG-*`) and minor synthetic typos (`Reocnciliation`, `f0or`). | Preserve originals untouched in `BS/DATASET/`; record in Phase 1B ground truth. |
| **ISS-005** | Medium | Dataset Size | 25 synthetic PNGs (1 case/state); insufficient for statistical generalization or SLM fine-tuning. | Position Review 1 truthfully as TRL 2–3 PoC; expand dataset in Stage B+. |
| **ISS-006** | Low | Folder Structure | `BS/DATASET/WB/` stores PNGs directly under `WB/` rather than `WB/1/`. | Handled cleanly via `relative_path` in `dataset_manifest.json`. |
| **ISS-007** | Low | Version Control | Workspace is not yet a Git repository. | **RESOLVED (Phase 1A):** Local Git repo initialized on `main` with `.gitignore` verified. |
| **SEC-001** | Medium | Account MFA | Root user MFA is currently not enabled (`0` devices). Deferred by project owner on 2026-12-19. | Recorded as open risk; do not repeatedly prompt for optional MFA. Revisit before write-capable IAM/cloud production. |
| **FIN-001** | Medium | Free Plan Expiry | Displayed AWS Free Plan period ends **18 June 2027** regardless of unused credits (`$80` protected reserve does not extend access automatically). | Complete final cloud demos before 10 June 2027 and maintain full local-first demo fallback. |

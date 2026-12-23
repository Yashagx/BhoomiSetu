# BhoomiSetu AI — Master Technical & Operational Handbook (`docs/MASTER_HANDBOOK.md`)

**Status:** Initialized in Phase 0A (Cumulative index linking to standalone phase handbooks).

---

## 1. Purpose
This handbook serves as the cumulative technical and operational guide for BhoomiSetu AI, linking the authoritative project governance registers and each standalone phase handbook (`docs/handbooks/PHASE_<ID>_HANDBOOK.md` and `.pdf`).

## 2. Authoritative Core References
- **Primary Blueprint:** [BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf)
- **Project Context & Boundaries:** [docs/PROJECT_CONTEXT.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/PROJECT_CONTEXT.md)
- **Architecture & Data Flow:** [docs/ARCHITECTURE.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/ARCHITECTURE.md)
- **Requirements Traceability:** [docs/REQUIREMENTS_TRACEABILITY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/REQUIREMENTS_TRACEABILITY.md)
- **Dataset Inventory:** [docs/DATASET_REGISTER.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/DATASET_REGISTER.md)
- **AWS Resources & Budget:** [docs/AWS_RESOURCE_REGISTER.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/AWS_RESOURCE_REGISTER.md), [docs/AWS_COST_TRACKER.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/AWS_COST_TRACKER.md)
- **Evaluation Plan:** [docs/RESEARCH_EVALUATION.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/RESEARCH_EVALUATION.md)

## 3. Phase Handbook Index
| Phase | Title | Status | Handbook Path |
| :--- | :--- | :--- | :--- |
| **Phase 0B** | AWS Readiness Verification | `DEFERRED` (Account Console) / `VERIFIED` (Docs) | [PHASE_0B_HANDBOOK.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/handbooks/PHASE_0B_HANDBOOK.md) · [PHASE_0B_HANDBOOK.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/handbooks/PHASE_0B_HANDBOOK.pdf) |
| **Phase 1A** | Local Application Foundation | `VERIFIED` (Complete) | [PHASE_1A_HANDBOOK.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/handbooks/PHASE_1A_HANDBOOK.md) · [PHASE_1A_HANDBOOK.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/handbooks/PHASE_1A_HANDBOOK.pdf) |
| **Phase 1B** | Dataset Engineering, Ground Truth & Explorer | `VERIFIED` (Infra Complete; human labels pending) | [PHASE_1B_HANDBOOK.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/handbooks/PHASE_1B_HANDBOOK.md) · [PHASE_1B_HANDBOOK.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/handbooks/PHASE_1B_HANDBOOK.pdf) · [Research Evidence PDF](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/review/PHASE_1B_DATASET_RESEARCH_EVIDENCE.pdf) |
| **Phase 1C** | PostgreSQL Database Architecture, Persistence & Financial Ledger | `VERIFIED` (Complete) | [PHASE_1C_HANDBOOK.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/handbooks/PHASE_1C_HANDBOOK.md) · [PHASE_1C_HANDBOOK.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/handbooks/PHASE_1C_HANDBOOK.pdf) · [Research Evidence PDF](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/review/PHASE_1C_DATABASE_RESEARCH_EVIDENCE.pdf) |
| **Phase 2A** | Investigation management and evidence preparation | `VERIFIED` | [Handbook](handbooks/PHASE_2A_HANDBOOK.md) · [PDF](handbooks/PHASE_2A_HANDBOOK.pdf) · [Research evidence](review/PHASE_2A_INVESTIGATION_RESEARCH_EVIDENCE.pdf) |
| **Phase 2B** | Advanced document management and human evidence comparison | `VERIFIED` | [Handbook](handbooks/PHASE_2B_HANDBOOK.md) · [PDF](handbooks/PHASE_2B_HANDBOOK.pdf) · [Research evidence](review/PHASE_2B_DOCUMENT_INTELLIGENCE_EVIDENCE.pdf) |

## 4. Current operating baseline

Start the application using the [recovery steps](SESSION_RECOVERY.md). For a demonstration, use the [Phase 2B handbook](handbooks/PHASE_2B_HANDBOOK.md) chapters on intake, region coordinates and reproduction. A case can retain archived documents and earlier versions. Cite the version that was actually reviewed. Back up PostgreSQL `48ac695e0a1e` and its referenced evidence using `scripts/backup-evidence.ps1`. Verify the manifest before a disposable restore. Human review and the technical eligibility contract are the current processing boundary.

## 5. Phase 2A operating history

Investigations and versioned evidence are local. Start with `.\scripts\start-dev.ps1`. Use the [current checkpoint](SESSION_RECOVERY.md) for verification commands. PostgreSQL revision `36a0bb7501d3` and the private document directory form a single recovery set. Back up both. The operational dashboard excludes dataset specimens and research replays. Readiness counts preparation items only. Model-based analysis and bulk operations remain deferred.

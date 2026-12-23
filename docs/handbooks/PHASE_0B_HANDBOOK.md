# BhoomiSetu AI — Phase 0B Handbook: AWS Readiness Verification

**Document Version:** `v1.0`  
**Phase Identifier:** `Phase 0B — AWS Readiness Verification (Docs-Verified; Account-Level Checks Deferred)`  
**Completion Date:** `19 December 2026`  
**Phase Status:** **`DEFERRED` (Account-level console checks)** / **`VERIFIED` (Official AWS documentation review)**  
**Project Owner:** Yash Agarwal (`ya1675@srmist.edu.in`), SRM Institute of Science and Technology  
**Cloud Spend in Phase 0B:** **`$0.00`** (zero models invoked, zero documents uploaded, zero resources created)

---

## 1. Executive Context & Why Account-Level Checks Were Deferred
At the start of Phase 0B, no restricted read-only IAM session (`BhoomiSetu-Observer`) existed — the browser remained on the unrestricted Root user IAM page, and the permanent policy prohibits autonomous operations under an unrestricted Root session as well as reopening the IAM setup loop during Phase 0B. Accordingly, all live account-level console inspections were cleanly classified **`DEFERRED`** and execution proceeded immediately to **Phase 1A (Local Application Foundation)**.

## 2. Verification Matrix (Truthful Status)

| Check Area | Status | Details & Evidence Basis |
| :--- | :---: | :--- |
| AWS Account Plan | `VERIFIED` (Phase 0A Console Home) | **AWS Free Plan** (`access ends when credits deplete or free period ends`) |
| Credits Balance & End Date | `VERIFIED` (Phase 0A Console Home) | **USD 200.00 remaining**; displayed plan expiration **18 June 2027** |
| Itemized `Billing → Credits` Split | `DEFERRED` | Requires owner snapshot or billing-scoped read-only IAM session |
| Existing AWS Budgets / Alerts | `DEFERRED` | Requires `Billing → Budgets` inspection |
| Existing Promo Resources (`OpenSearch`, `Secrets Mgr`, `KMS`, `Backup`, etc.) | `DEFERRED` | Watchlist preserved from Console Home *Recently visited* signal |
| Amazon Bedrock Regional Docs (`ap-south-1`) | `VERIFIED` (Docs Only) | Official AWS docs confirm **Amazon Nova** (`Micro`/`Lite`/`Pro`) and **Titan Text Embeddings V2** support in `ap-south-1` |
| Amazon Bedrock Account Invocation Access | `DEFERRED` | Catalog listing ≠ invocation permission; **zero models invoked** |
| Amazon Textract Language Docs | `VERIFIED` (Docs Only) | Official AWS docs: **English-only** (`Queries`/`Expense`/`ID`/handwriting), **6 Latin** (`Forms`), **40+ incl. Hindi** (`DetectText`/`Tables`/`Layout`/`Signatures`); **no `ta`/`kn`/`mr`/`te`/`bn`** |
| Amazon S3 Free Tier & Policy | `VERIFIED` (Docs Only) | Always Free 5 GB Standard / 20k GET / 2k PUT per month; live bucket creation deferred to Phase 2C |

## 3. Updated Model & Pricing Caveats
- All published AWS pricing (e.g., Nova Micro `~$0.035/$0.14`, Nova Lite `~$0.06/$0.24`, Nova Pro `~$0.80/$3.20` per 1M tokens; Textract `$0.0015`/pg DetectText, `$0.015`/pg Tables, `$0.050`/pg Forms) is **model-specific, region-specific, and date-dependent**. Re-verify live `ap-south-1` rates on the AWS Pricing Calculator / Console before enabling `AWS_EXECUTION_ENABLED=true`.
- **No paid model agreements, subscriptions, or cross-region transfers were activated.**

## 4. Binding Financial Guardrails Carried Into Phase 1A+
- **Cumulative Cap (Dec 2026 – Jun 2027):** `USD 120.00`
- **Protected Reserve:** `USD 80.00`
- **Out-of-Pocket Allowed:** `USD 0.00`
- **Phase 0B & Phase 1A Cloud Spend Authorization:** `USD 0.00`
- **Default Flag:** `AWS_EXECUTION_ENABLED=false`

## 5. Key Risks & Recommended Resolution
1. **`ISS-001` (High):** Pre-existing promo resources (`OpenSearch`, `Secrets Manager`, `KMS`, `Backup`) remain uninspected — verify via owner check or `BhoomiSetu-Observer` before any cloud execution phase (`2C` / `3B`).
2. **`ISS-002` (High):** Textract cannot process Indic scripts (`ta`, `kn`, `mr`, `te`, `bn`) — Phase 3A must benchmark local `Tesseract`/`PaddleOCR` + selective Nova Lite vision.
3. **`FIN-001` (Med):** Free Plan ends **18 June 2027** — schedule final cloud demos before **10 June 2027**.

## 6. Quick Viva Q&A (Phase 0B)
1. **Why wasn't live AWS Bedrock invoked in Phase 0B?** No restricted IAM session was active, Phase 0B forbids paid model invocations (`$0` cap), and catalog documentation does not require invocation.
2. **What is the difference between Bedrock catalog availability and invocation permission?** Seeing a model in docs/catalog only means AWS offers it in that region; invocation requires account-level access grants, IAM permissions, and compliance with plan/agreement terms.
3. **Why did Phase 0B not block Phase 1A?** Local-first architecture (`MockLLMProvider`, `MockOCRProvider`, `LocalStorageProvider`, FastAPI, React) decouples development from cloud access at `$0` cost.
4. **Why verify Textract docs before uploading documents?** Uploading Tamil/Kannada/Marathi/Telugu/Bengali records to Textract wastes credits on unsupported scripts.
5. **Can you guarantee $200 covers everything through June 2027?** No — prices vary over time, the Free Plan closes on 18 June 2027 regardless of unused credits, and `$80` is kept as an untouchable reserve.

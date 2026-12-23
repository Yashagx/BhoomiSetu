# BhoomiSetu AI — Phase 0A Technical & Academic Handbook

**Document Version:** `v1.0`  
**Phase Identifier:** `Phase 0A — Project Discovery, Architecture and AWS Onboarding`  
**Completion Date:** `19 December 2026`  
**Project Owner & Primary Researcher:** Yash Agarwal (`ya1675@srmist.edu.in`)  
**Institution:** Department of Computational Intelligence, School of Computing, SRM Institute of Science and Technology, Kattankulathur Campus, Chennai  
**Course:** VIII Semester Major Project (`21CSP401L` / `21CSP402L`)  
**Academic Milestones:** Review 1 (`9 January 2027`, Target TRL 2–3) · Final Research Prototype (`June 2027`, v1.0)  
**Primary Source of Truth:** [BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf)

> **Truthfulness Notice:** BhoomiSetu AI is currently an **LLM/SLM-powered, domain-specialized multi-agent intelligence framework** (not a newly trained foundation LLM). All application code, agents, APIs, UI, database tables, and cloud integrations remain **PROPOSED / NOT STARTED** at the end of Phase 0A. Only discovery, dataset verification, architecture, governance, policies, Console Home / IAM summary checks, and official AWS documentation analysis are **VERIFIED / IMPLEMENTED**.

---

## Table of Contents
1. [Project Introduction & Overview](#1-project-introduction--overview)
2. [Problem Statement & Real-World Use Case](#2-problem-statement--real-world-use-case)
3. [Research Motivation & Positioning](#3-research-motivation--positioning)
4. [Project Objectives & Human-in-the-Loop Boundaries](#4-project-objectives--human-in-the-loop-boundaries)
5. [Approved Synthetic Dataset Understanding](#5-approved-synthetic-dataset-understanding)
6. [Dataset Integrity Verification](#6-dataset-integrity-verification)
7. [Proposed System Architecture](#7-proposed-system-architecture)
8. [BRAHMA — Central Orchestrator](#8-brahma--central-orchestrator)
9. [All Seven Proposed Intelligence Agents](#9-all-seven-proposed-intelligence-agents)
10. [Proposed Technology Stack](#10-proposed-technology-stack)
11. [AWS Account & Credit Findings](#11-aws-account--credit-findings)
12. [AWS Service Explanations (Student-Friendly)](#12-aws-service-explanations-student-friendly)
13. [AWS & Local-First Hybrid Architecture](#13-aws--local-first-hybrid-architecture)
14. [Foundation Model Selection Strategy (Bedrock)](#14-foundation-model-selection-strategy-bedrock)
15. [Multilingual OCR Challenges & Textract Limits](#15-multilingual-ocr-challenges--textract-limits)
16. [AWS Financial Policy & Cost-Control Architecture](#16-aws-financial-policy--cost-control-architecture)
17. [Security Architecture & IAM Concepts Explained](#17-security-architecture--iam-concepts-explained)
18. [Project Directory Structure](#18-project-directory-structure)
19. [Governance Documentation & Traceability](#19-governance-documentation--traceability)
20. [Research Evaluation & Benchmarking Strategy](#20-research-evaluation--benchmarking-strategy)
21. [Current Implementation Status](#21-current-implementation-status)
22. [Review 1 & Full-Project Roadmap](#22-review-1--full-project-roadmap)
23. [Identified Risks & Mitigations](#23-identified-risks--mitigations)
24. [Verified Findings vs. Remaining Assumptions](#24-verified-findings-vs-remaining-assumptions)
25. [Demonstration Guide (Phase 0A Walkthrough)](#25-demonstration-guide-phase-0a-walkthrough)
26. [Viva & Technical Interview Q&A (22 Questions)](#26-viva--technical-interview-qa-22-questions)
27. [Next Development Steps (Phase 0B & Beyond)](#27-next-development-steps-phase-0b--beyond)

---

## 1. Project Introduction & Overview
- **Phase Name:** Project Discovery, Architecture and AWS Onboarding (`Phase 0A`)
- **Objective:** Establish complete blueprint/workspace/dataset understanding, freeze immutable checksums, design the modular multi-agent architecture, capture initial read-only AWS Console facts, enforce permanent autonomous-execution and financial governance, and prepare Review 1 readiness without writing premature business logic or incurring cloud charges.
- **Prerequisites:** 10-page Technical Blueprint PDF, 25 guide-approved synthetic PNG land records, local Windows 11 development machine, AWS account access.
- **Starting Condition:** Blueprint, `BS/` PDFs, `Major Project.zip`, and 25 PNGs existed; no governance, manifest, repository architecture, or AWS verification existed.
- **Completion Condition:** Manifest verified (`25/25` SHA-256), governance and AWS assessment suites complete, Console Home / IAM summary recorded, `$120` ceiling / `$80` reserve policy locked, handbook (`.md` + `.pdf`) and handover delivered.
- **One-Sentence Project Summary:** *BhoomiSetu AI helps organizations understand complex documents and external context, connect related facts, detect inconsistencies, and produce traceable findings for human review.*

## 2. Problem Statement & Real-World Use Case
Public authorities, legal reviewers, and compliance teams receive heterogeneous scanned documents — ownership extracts, sale deeds, mutation proceedings, survey sketches, tax receipts, and dispute notices — alongside official notices, news, and geospatial data. Manual verification is slow, error-prone, and fragmented. Generic PDF chatbots summarize prose well but fail on structured verification because they lose cross-document entity links, deterministic numeric/date arithmetic, and verifiable page-level citations.

**Flagship Scenario — Highway Land Acquisition:** A fictional government authority plans a highway through multiple villages. Each parcel dossier contains ~5 heterogeneous state-specific records. Documents may show owner vs. purchaser lags, pending mutations, conflicting land measurements (e.g., `2.40 vs 2.25 Acres` or `1,020 vs 1,120 sq.m.`), arithmetic sum mismatches, cross-state typo references, or boundary disputes. BhoomiSetu ingests, structures, connects, compares, verifies, and reports those findings — **without making legal title determinations**.

## 3. Research Motivation & Positioning
- **Research Proposition:** Evidence-grounded multi-agent reasoning combining heterogeneous documents, knowledge graphs, deterministic rules, and critic verification outperforms generic single-LLM prompting or PDF summarization on measurable accuracy, citation faithfulness, and cost efficiency.
- **Accurate Positioning (`DEC-001`):** Currently an **LLM-powered, domain-specialized framework** using existing foundation models (Amazon Bedrock), schemas, rules, graphs, and orchestration. Do **not** call it a "BhoomiSetu SLM" until genuine fine-tuning, versioning, and benchmarking occur in Stage D (only if data and compute justify).
- **Domain Reusability:** Land acquisition is the **first validation domain**. Core orchestration, OCR routing, entity resolution, graph storage, and critic verification stay generic behind **domain adapters** (`land_acquisition`, future `infrastructure_tender`, `property_due_diligence`, `legal_case`, `government_compliance`).

## 4. Project Objectives & Human-in-the-Loop Boundaries
BhoomiSetu AI is strictly **decision support**. It must **NEVER** independently declare:
1. Legal ownership or title validity
2. Fraud or criminal liability
3. Compensation entitlement
4. Tender eligibility or award/rejection
5. Environmental illegality

Every finding must explicitly separate **evidence**, **observations**, **assumptions**, **inferences**, **uncertainty**, and **recommended human-review actions**.

## 5. Approved Synthetic Dataset Understanding
The starter dataset comprises **25 guide-approved synthetic PNG images** across **5 Indian states** (`5 states × 1 case × 5 docs`), preserved untouched in `BS/DATASET/`:

| Case ID | State | Document Set (Heterogeneous!) | Scripts Observed | Key Planted / Observed Anomalies |
| :--- | :--- | :--- | :--- | :--- |
| `CASE-TN-001` | Tamil Nadu | Patta Chitta, Sale Deed, FMB, Mutation, Dispute Notice | Tamil + English (Sale Deed English-only) | Mutation lag (`R. Srinivasan` vs `Arjun Raman`); `2.40` vs `2.25 Ac`; boundary side diffs; active dispute notice |
| `CASE-KA-001` | Karnataka | RTC Pahani, Survey Sketch, MR Extract, Form 11A, e-Swathu Form 9 | Kannada + English (all 5 bilingual) | Mutation lag (`Raghavendra Murthy` vs `Ananya Rao`); `223` vs `215 sq.m.`; dimension mismatch; no Sale Deed image |
| `CASE-MH-001` | Maharashtra | 7/12 Utara, Form 8A, Property Card, Ferfar, Sale Deed | **Marathi-only body** (`7/12`, `Form 8A`); Marathi+English (3) | Mutation lag; `1,020` vs `1,120 sq.m.`; **cross-state typo** (`DOC-MH-003` cites `TN-*` IDs) |
| `CASE-TG-001` | Telangana | ROR 1-B, Passbook, Pahani, Sethwar, Mutation | Telugu + English (aged/handwritten `Sethwar`) | Mutation lag; **arithmetic mismatch** (`1.34 + 1.16 = 2.50` vs `3.10 Ac` stated) |
| `CASE-WB-001` | West Bengal | ROR Khatian, Certified Copy, Sale Deed, Khajna Receipt, Mutation | **Bengali-only body** (`Sale Deed`); Bengali+English (4) | Mutation lag; `0.120` vs `0.150 Ac`; **cross-state typo** (`DOC-WB-003` cites `TG-*` IDs) |

## 6. Dataset Integrity Verification
- **SHA-256 Manifest:** [datasets/manifests/dataset_manifest.json](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/datasets/manifests/dataset_manifest.json) tracks `document_id`, `case_id`, `relative_path`, `state`, `language`, `document_type`, `file_size`, `checksum_sha256`, `version`, and status fields.
- **Verified Checksum Run (2026-12-19):** Python hash check confirmed **`25 / 25` live PNGs match their recorded SHA-256 digests**. Prior backup comparison against `Major Project.zip` also recorded `25 / 25` exact matches (`0` mismatches).
- **Strict Rules:** Never overwrite originals in `BS/DATASET/`, never silently "fix" typos/discrepancies (they are research test cases), and strictly isolate `datasets/ground_truth/` from runtime inference pipelines (`DEC-005`).
- **Folder Note:** `TN`, `KA`, `MH`, `TG` sit inside `<State>/1/`, whereas `WB` sits directly inside `BS/DATASET/WB/`.

## 7. Proposed System Architecture
```mermaid
flowchart TB
    UI["React + TS + Vite + Tailwind + Cytoscape.js"] --> API["FastAPI REST (/v1/cases, /documents, /analyze, /jobs)"]
    API --> BRAHMA["BRAHMA Central Orchestrator (LangGraph)"]
    BRAHMA --> DOC["1. Document Agent"]
    BRAHMA --> ENT["2. Entity Agent"]
    BRAHMA --> REAS["3. Legal/Cross-Doc & 4. Temporal"]
    BRAHMA --> CRIT["7. Verification & Critic Agent"]
    BRAHMA -.-> OPT["5. News & 6. Geospatial (Stage C)"]
    DOC & REAS & CRIT --> GUARD["ModelRouter + CostGuard (Mock / Bedrock)"]
    API & BRAHMA --> STORE["PostgreSQL + NetworkX + Local/S3 Storage"]
```
- **Target Repo Layout:** `apps/{web,api}`, `core/{orchestrator,state,contracts,model_router,configuration,security,observability}`, `agents/`, `adapters/{domains,providers}`, `pipelines/`, `knowledge/`, `rules/`, `sources/`, `datasets/`, `eval/`, `infra/`, `tests/`, `docs/`, `scripts/`.
- **Provenance Contract:** Every extracted field carries `source_document_id`, `page`, bounding box/span, `raw_text`, `normalized_value`, `extraction_method`, `model_version`, `timestamp`, and decomposed confidence (`extraction`, `entity_match`, `reasoning`).

## 8. BRAHMA — Central Orchestrator
BRAHMA is a **bounded, explicit LangGraph state machine** (not a separately trained model and not an uncontrolled agent chat loop). It generates case/job IDs, tracks shared typed state, routes only required agents, enforces retry/token/cost caps, invokes deterministic Python checks before LLM prose, records inter-agent disagreements instead of forcing fake consensus, invokes the Critic before emitting findings, and logs full execution traces.

## 9. All Seven Proposed Intelligence Agents
| # | Agent | Core Responsibility | Review 1 Scope |
| :-: | :--- | :--- | :---: |
| **1** | **Document Intelligence** | Preprocessing, OCR, layout, classification, schema extraction, provenance | **Core PoC** |
| **2** | **Entity Intelligence** | Person/org/parcel resolution, alias handling, duplicate detection, graph edges | **Core PoC** |
| **3** | **Legal / Cross-Doc Reasoning** | Deterministic area/ID/owner checks + source-cited rules + LLM explanations | **Core (cross-doc)** |
| **4** | **Temporal Reasoning** | Date normalization, event sequencing, mutation-lag & gap detection | **Deterministic MVP** |
| **5** | **News Intelligence** | Permitted sources (PIB, e-Gazette, state portals, GDELT) with URL provenance | Stage C (deferred) |
| **6** | **Geospatial Intelligence** | CRS-aware proximity/intersection (GeoPandas/Shapely, OSM/Bhuvan/Mappls) | Stage C (deferred) |
| **7** | **Verification & Critic** | Check every finding against raw evidence; reject unsupported claims; log disagreement | **Core PoC** |

## 10. Proposed Technology Stack
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, React Router, Cytoscape.js (graph), Leaflet (future maps).
- **Backend:** Python `3.13.2`, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL.
- **Orchestration & AI:** LangGraph, Amazon Bedrock (opt-in), Mock providers, deterministic Python rules.
- **OCR:** Tesseract 5 (+ Indic packs), PaddleOCR, OpenCV, Pillow, PyMuPDF, selective Amazon Textract (English/Latin only).
- **Knowledge:** NetworkX (local graph), PostgreSQL, FAISS/pgvector (Stage B if justified).
- **Testing:** `pytest`, `Vitest`, `Playwright`.
- **Verified Local Gaps:** `psql`, `tesseract`, `pytesseract`, `pytest`, `alembic` must be installed in Phases 1A–3A.

## 11. AWS Account & Credit Findings
Read-only Console Home & IAM Dashboard checks performed on **19 December 2026** (masked account ID `********7454`, zero mutations, zero secrets captured):
- **Account Plan:** **AWS Free Plan** (`VERIFIED` on Console Home) — *"Credits cover your free plan costs. Your access to AWS services will end when credits are depleted or free period ends."*
- **Displayed Credits Remaining:** **USD 200.00** (`VERIFIED` on Console Home; itemized `$100` sign-up + `$100` promo rewards `UNVERIFIED` pending `Billing → Credits`).
- **Displayed Plan Expiration:** **18 June 2027** (`183 days remaining` on 19 Dec 2026).
- **Active Region:** **`ap-south-1` (Asia Pacific — Mumbai)**.
- **IAM Counts:** `0` users, `0` user groups, `3` roles (uninspected), `0` customer-managed policies, `0` identity providers, `0` active root access keys, `0` MFA devices (**optional MFA deferred**).
- **Recently Visited Services Signal (promo activity watchlist for Phase 0B):** `OpenSearch Service`, `Secrets Manager`, `KMS`, `AWS Backup`, `CloudTrail`, `CloudWatch`, `Lambda`, `Systems Manager`, `CodePipeline`, `Cognito`, `AppSync`, `Resource Explorer`, `User Notifications`, `Billing`.
- **Unfinished IAM Draft:** `BhoomiSetu-Observer` creation form was cleanly **Cancelled** (`IAM users (0)` confirmed).

## 12. AWS Service Explanations (Student-Friendly)
- **Amazon Bedrock:** AWS's managed "model shelf" — lets you call foundation models (like Amazon Nova or Anthropic Claude) over a single secure API, paying only per token instead of renting expensive GPU servers.
- **Amazon Textract:** AWS's managed OCR & document-analysis API for printed English/Latin scans, tables, and forms — **not suitable for Tamil/Kannada/Marathi/Telugu/Bengali**.
- **Amazon S3:** Durable, private cloud object storage (like an encrypted folder in the cloud) with an Always Free 5 GB Standard tier.
- **AWS IAM:** Access-control gatekeeper deciding *who* (users/roles) can do *what* (policies) on *which* AWS resources.
- **AWS Budgets & CloudWatch:** Spend-monitoring alarms and execution logs. *Important:* Budgets send **alerts**, not guaranteed hard stop switches!
- **Lambda & API Gateway:** Serverless functions and HTTPS endpoints for lightweight temporary demos without running 24/7 servers.

## 13. AWS & Local-First Hybrid Architecture
Local machine runs React, FastAPI, PostgreSQL, NetworkX, Tesseract/PaddleOCR, and `MockLLMProvider` at **`$0.00` cloud cost**. AWS is invoked strictly **opt-in** (`AWS_EXECUTION_ENABLED=false` default) through `CostGuard` for Amazon Bedrock, private S3 storage, selective English Textract, and short-lived demo deployment. **Explicitly excluded:** EC2, RDS, NAT Gateway, Neptune, OpenSearch clusters, GPU instances, persistent SageMaker endpoints, persistent ECS, Provisioned Throughput.

## 14. Foundation Model Selection Strategy (Bedrock)
Based on official AWS docs (`UNVERIFIED` for live account invocation until Phase 0B/3B):
- **Primary Low-Cost Candidate:** **Amazon Nova Lite** (~`$0.06` in / `$0.24` out per 1M tokens; text + vision; documented in `ap-south-1`).
- **Ultra-Low-Cost Text Routing:** **Amazon Nova Micro** (~`$0.035` in / `$0.14` out per 1M tokens; text-only).
- **Escalation / Hard Cases & Critic:** **Amazon Nova Pro** (~`$0.80` in / `$3.20` out per 1M tokens; ~13× Lite, used selectively).
- **Future Embeddings (Stage B):** **Titan Text Embeddings V2** (`amazon.titan-embed-text-v2:0`, documented in `ap-south-1`).
- **Baselines / Alternatives:** Claude Haiku/Sonnet (higher cost; check cross-region profiles & Marketplace terms).

## 15. Multilingual OCR Challenges & Textract Limits
Official AWS docs (`docs.aws.amazon.com/textract`) classify Textract support into 3 tiers:
1. **English only:** `Queries`, `AnalyzeExpense`, `AnalyzeID`, handwriting.
2. **en, fr, de, it, pt, es:** `Forms` (key-value pairs).
3. **40+ languages (includes Hindi):** `DetectDocumentText`, `Tables`, `Signatures`, `Layout` — **does NOT include Tamil, Kannada, Marathi, Telugu, or Bengali**.

Because `MH` (`7/12`, `Form 8A`) has Marathi-only bodies and `WB` (`Sale Deed`) has a Bengali-only body, Phase 3A must benchmark **Tesseract 5 (+ Indic packs)**, **PaddleOCR**, **Amazon Textract (English/Latin only)**, and **Bedrock Nova Lite multimodal vision** behind one `OCRProvider` adapter.

## 16. AWS Financial Policy & Cost-Control Architecture
Permanent policy superseding the earlier `$80` draft:
- **Observed Credits:** `USD 200.00` (Free Plan, displayed end `18 June 2027`).
- **Cumulative Project Ceiling (Dec 2026 – Jun 2027):** **`USD 120.00`** (total, NOT monthly or per-phase).
- **Protected Unused Reserve:** **`USD 80.00`** (never spend).
- **Out-of-Pocket Allowed:** **`USD 0.00`** (no Paid Plan upgrade, no cards, no external paid APIs).
- **Maximum Allocations:** Bedrock `$40`, Textract `$10`, S3 `$3`, Lambda/API GW `$5`, Temp Deploy `$12`, DB/Supporting `$5`, Research Experiments `$15`, Monitoring/Misc `$5`, Contingency `$25` = **`$120.00`**.
- **Scenario B Target:** **`$60.00` total** (~`$0.10–$0.30` per 5-doc case using Nova Lite + local OCR).
- **`CostGuard` Thresholds:** `$30` (info), `$60` (review), `$90` (restrict non-essential), `$105` (disable optional), **`$110` (suspend chargeable app ops; `$10` billing-lag buffer)**.
- **Disclaimer:** App-level `CostGuard` prevents runaway app spend, not manual console actions or billing delays.

## 17. Security Architecture & IAM Concepts Explained
**Student-Friendly IAM Guide:**
- **IAM User:** A named human/login identity with long-term credentials (e.g., future `BhoomiSetu-Observer` with console password only, **no access keys**).
- **IAM Role:** A temporary "hat" a service, app, or user assumes for a short time using short-lived tokens — **safer than static keys**.
- **IAM Policy:** A JSON permission document stating `Allow`/`Deny`, `Action`, and `Resource` (e.g., `ViewOnlyAccess` lets you read resource metadata but not edit resources, read S3 file contents, or read secret values).
- **MFA (Multi-Factor Authentication):** A second proof beyond your password (authenticator app / passkey). *Currently deferred (`SEC-001`) by project owner decision; no repeated prompting during local dev.*
- **Least Privilege:** Give every identity the **smallest** permissions needed (`Observer` → read metadata; `Developer` → scoped dev testing; `Runtime` → single S3 prefix + allowlisted Bedrock models).
- **Untrusted Input Defense:** Uploaded PDFs/PNGs/OCR text/news are treated as **untrusted data** to defeat prompt injection.

## 18. Project Directory Structure
Currently populated: `BS/`, `datasets/manifests/`, `docs/{aws,governance,handbooks,handovers}/`, `AGENTS.md`, `README.md`, `.gitignore`, `.env.example`, `BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf`, `Major Project.zip`. Planned application directories (`apps/`, `core/`, `agents/`, `adapters/`, `pipelines/`, `knowledge/`, `rules/`, `sources/`, `eval/`, `infra/`, `tests/`, `scripts/`) are created progressively starting **Phase 1A** (no premature empty scaffolding).

## 19. Governance Documentation & Traceability
All 19 master governance files plus `docs/governance/AUTONOMOUS_DEVELOPMENT_POLICY.md` and the 8 `docs/aws/*.md` reports are established and cross-linked from [README.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/README.md) and [docs/MASTER_HANDBOOK.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/MASTER_HANDBOOK.md). Requirements `FR-01`–`FR-19` and `NFR-01`–`NFR-08` are mapped to modules, APIs, tests, AWS dependencies, and milestones in [docs/REQUIREMENTS_TRACEABILITY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/REQUIREMENTS_TRACEABILITY.md).

## 20. Research Evaluation & Benchmarking Strategy
- **Metrics:** Document Extraction (CER, WER, exact match, field P/R/F1), Entity Resolution (P/R/F1, false merges/missed matches), Discrepancy Detection (P/R/F1, confusion matrix), Evidence/Critic (citation correctness, unsupported-claim rate, abstention quality), Efficiency (latency, tokens, cost/case, retries).
- **Baselines:** (1) Generic LLM prompt, (2) Single structured LLM, (3) Deterministic rules only, (4) RAG without graph, (5) BhoomiSetu multi-agent + graph + rules + critic.
- **Sample Limitation:** 25 synthetic docs (1 case/state) demonstrate **TRL 2–3 proof of concept**, NOT statistical generalization.

## 21. Current Implementation Status
- **VERIFIED / IMPLEMENTED:** Blueprint read, 25-PNG dataset verified (`25/25` SHA-256), governance + autonomous + financial policies, Console Home & IAM Dashboard snapshot, 8 `docs/aws/*.md` reports, Phase 0A handbook (`.md` + `.pdf`), handover.
- **PARTIALLY VERIFIED:** AWS discovery (Console Home & IAM counts verified; deep billing/resource/model console checks deferred to Phase 0B).
- **DEFERRED:** `BhoomiSetu-Observer` creation (Phase 0C), optional MFA (`SEC-001`), News/Geospatial/Legal agents (Stage C), SLM fine-tuning (Stage D).
- **NOT STARTED:** Git init (1A), ground truth (1B), DB (1C), API/UI (2A–2B), S3/OCR/Bedrock/Agents/Eval (2C–6C).

## 22. Review 1 & Full-Project Roadmap
- **Stage A (18 Dec 2026 – 9 Jan 2027, TRL 2–3):** Phases 0A–6C (Review 1 core slice: upload 5 docs → OCR/extract → graph → detect ≥1 discrepancy → Critic verify → report + evaluation table).
- **Stage B (Jan–Feb 2027, v0.2):** Multilingual OCR, cross-script entity resolution, temporal/graph depth, expanded dataset.
- **Stage C (Mar–Apr 2027, v0.3):** Stable `/v1/*` APIs, Infrastructure Tender adapter demo, News & Geospatial & Legal agents, baseline comparisons.
- **Stage D (May–Jun 2027, v1.0):** Model routing, optional SLM experiment, hardening, SDK prototype, temporary AWS demo **(teardown before 18 June 2027 Free Plan expiry)**.

## 23. Identified Risks & Mitigations
- **`ISS-001` (High):** Uninspected promotional resources (`OpenSearch`, `Secrets Manager`, `KMS`, `Backup`) → Inspect first in Phase 0B.
- **`ISS-002` (High):** Textract lacks Indic scripts (`ta/kn/mr/te/bn`) → Hybrid Tesseract/PaddleOCR/Nova Lite benchmark in Phase 3A.
- **`ISS-003` (Med):** Missing local `psql` & `tesseract` → Install in Phases 1C / 3A.
- **`ISS-004` (Med):** Cross-state typo artifacts in synthetic images → Preserve untouched; label in Phase 1B ground truth.
- **`FIN-001` (Med):** Free Plan ends `18 June 2027` → Complete cloud demos by `10 June 2027`; keep local demo fallback.
- **`SEC-001` (Med):** Optional MFA deferred → Revisit before write-capable IAM/cloud production.

## 24. Verified Findings vs. Remaining Assumptions
- **Verified:** 10-page blueprint; `25/25` dataset SHA-256 hashes; Windows toolchain (`Python 3.13.2`, `Node 22.20`, `Git 2.46`, `AWS CLI 1.44.78`); Console Home (`AWS Free Plan`, `$200.00`, `18 June 2027`, `ap-south-1`); IAM counts (`0` users, `3` roles, `0` root keys, `0` MFA); official AWS docs for Free Plan, Nova/Titan in `ap-south-1`, Textract language tiers.
- **Assumed / Unverified:** Itemized `Billing → Credits` breakdown; absence of active promotional resources; live per-account Bedrock invocation access & exact current rates; local OCR accuracy on Indic scripts.

## 25. Demonstration Guide (Phase 0A Walkthrough)
1. Show `BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf` and explain the Pivot from single-domain tool to adapter-driven framework.
2. Open `datasets/manifests/dataset_manifest.json` and run the 1-line Python SHA-256 verification showing `25 / 25` integrity.
3. Open `BS/DATASET/MH/1/7 12 Utara.png` and `WB/DEED OF ABSOLUTE SALE.png` to illustrate the real Indic-only OCR research challenge.
4. Walk through `docs/ARCHITECTURE.md` (BRAHMA + 7 agents + provenance contract) and `docs/aws/AWS_FINANCIAL_STRATEGY.md` (`$200` Free Plan / `$120` cap / `$80` reserve).
5. Honestly state Review 1 status: Phase 0A is discovery, governance, and architecture — **no application code or model accuracy is claimed yet**.

## 26. Viva & Technical Interview Q&A (22 Questions)
1. **Is BhoomiSetu AI a newly trained LLM?** No. It is an LLM/SLM-powered multi-agent framework orchestrating existing foundation models, schemas, rules, graphs, and critic checks. Calling it a custom SLM requires genuine fine-tuning, versioning, and benchmarking.
2. **Why not just use ChatGPT / a generic PDF chatbot?** Generic chatbots summarize prose without preserving structured entity graphs, deterministic arithmetic/date checks, exact field provenance, or critic-verified abstention.
3. **What is BRAHMA?** A bounded LangGraph state-machine orchestrator coordinating specialized agents with typed state, retry/token caps, disagreement logging, and deterministic-first routing.
4. **Why avoid uncontrolled multi-agent chat loops?** Chat loops waste tokens, loop unpredictably, hallucinate consensus, and fail reproducibility — bad for both cost (`$120` cap) and academic benchmarking.
5. **Why keep land acquisition behind a domain adapter?** So the core engine (`OCR`, `entity resolution`, `graph`, `critic`) is reusable for infrastructure tenders, due diligence, and legal compliance without hardcoding land-ownership rules.
6. **Why deterministic Python checks alongside LLMs?** Exact arithmetic (`1.34 + 1.16 = 2.50 ≠ 3.10 Ac`), unit conversions, dates, and ID comparisons fail silently in pure LLMs; Python yields 100% reproducible results at zero token cost.
7. **What is evidence-first provenance?** Every finding references `source_document_id`, page, bounding box/span, raw vs. normalized value, method, model version, and decomposed confidence (`extraction`, `entity_match`, `reasoning`).
8. **Why does the Critic record disagreement instead of forcing consensus?** Forcing agreement hides ambiguity. Surfacing inter-agent disagreement tells the human investigator where primary verification is mandatory.
9. **What can BhoomiSetu never independently decide?** Legal title/ownership, fraud, criminal liability, compensation entitlement, tender eligibility, or environmental illegality.
10. **Why not fix typos like `TN-*` inside the Maharashtra Property Card?** Those quirks and intentional discrepancies are controlled test cases; altering approved originals invalidates dataset integrity and evaluation honesty.
11. **Why isolate `datasets/ground_truth/` from runtime inference?** To prevent data leakage so precision/recall/F1 reflect true system capability rather than peeking at expected answers.
12. **Why is SHA-256 used in both the manifest and `CostGuard`?** In the manifest it detects tampering with approved originals; in `CostGuard` it prevents paying twice to OCR or extract identical unchanged files.
13. **Why can't Amazon Textract handle the entire dataset?** Official AWS docs confirm Textract lacks Tamil, Kannada, Marathi, Telugu, and Bengali support across its APIs.
14. **How will Phase 3A solve Indic OCR?** Benchmark local Tesseract 5 (`tam/kan/mar/tel/ben+eng`), PaddleOCR, Textract (English-only), and Bedrock Nova Lite multimodal vision behind one `OCRProvider` interface.
15. **Why choose Amazon Nova Lite over Claude Sonnet as the primary candidate?** Nova Lite (~`$0.06/$0.24` per 1M tokens) is ~30–40× cheaper than Sonnet, supports text + image inputs, and is documented in `ap-south-1`.
16. **Why `ap-south-1` (Mumbai)?** Lowest latency and Indian data-residency alignment, with documented support for Amazon Nova and Titan Text Embeddings V2.
17. **What is the difference between an IAM User and an IAM Role?** An IAM User has long-term credentials for a named identity; an IAM Role grants temporary, short-lived credentials assumed on demand — safer and preferred for apps/services.
18. **Why didn't we give `BhoomiSetu-Observer` `AdministratorAccess`?** Principle of least privilege: discovery only needs metadata viewing (`ViewOnlyAccess`), never write, delete, secret-value, or billing-modification rights.
19. **Why is the project cap `$120` when `$200` credits are displayed?** `$80` is a protected unused reserve against delayed billing, hidden costs, or unexpected drops; `$200` is never treated as spending authorization.
20. **Do AWS Budgets alerts stop spending automatically?** No! Budgets only send notifications. True protection combines the AWS Free Plan, `CostGuard` pre-flight reservation (`$110` cutoff), local-first defaults, and manual reconciliation.
21. **Why is the Free Plan end date (`18 June 2027`) critical?** Unused credits do not automatically extend Free Plan access past that date; cloud demos must finish beforehand with a working local fallback.
22. **Can 25 synthetic documents prove statistical generalization?** No. They support a controlled TRL 2–3 proof of concept and pipeline testing; broader evaluation requires expanded labelled data in Stage B+.

## 27. Next Development Steps (Phase 0B & Beyond)
- **Phase 0B (Recommended Next):** Itemize `Billing → Credits`/`Budgets`, audit promotional-activity services (`OpenSearch`, `Secrets Manager`, `KMS`, `Backup`, etc.) for hidden charges, and confirm live `ap-south-1` Bedrock/Textract/S3 catalog availability.
- **Phase 0C:** Configure least-privilege IAM roles (`Observer`, `Developer`, `Runtime`), AWS Budgets alerts (`$30/$60/$90/$105/$110`), and local scoped auth.
- **Phase 1A–6C:** Build local repo skeleton, ground-truth labels, PostgreSQL + `aws_usage_ledger`, FastAPI/React, OCR benchmark, Bedrock + `CostGuard` router, BRAHMA LangGraph PoC, Critic, Evaluation & Review 1 demo.

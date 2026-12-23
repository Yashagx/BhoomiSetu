# BhoomiSetu AI — Project Context (`docs/PROJECT_CONTEXT.md`)

**Authoritative Source:** [BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf)

---

## 1. Academic & Organizational Identity
- **Project Name:** BhoomiSetu AI
- **Primary Researcher / Developer:** Yash Agarwal (`ya1675@srmist.edu.in`)
- **Teammate (from Review 0 / Planner records):** Aaniya Jain (`aj2101@srmist.edu.in`)
- **Academic Guide:** Annie Ma'am (`annieu@srmist.edu.in`) | **Panel Head / Scrum Oversight:** Jackulin Ma'am (`jackulia@srmist.edu.in`)
- **Institution:** Department of Computational Intelligence, School of Computing, SRM Institute of Science and Technology, Kattankulathur Campus, Chennai
- **Course:** VIII Semester Major Project (`21CSP401L` / `21CSP402L`, Product-Oriented Project with TRL Assessment)
- **Key Dates:**
  - Review 1: **9 January 2027** (Expected maturity: **TRL 2–3**, 20-minute live demo + signed Project Validation Form)
  - Target Prototype Completion: **June 2027**

## 2. Project Evolution & Vision
- **Review 0 Baseline (Oct–Dec 2026):** Focused specifically on India's land acquisition workflow—document cross-verification, parcel risk scoring, Social Impact Assessment (SIA) summarization, and grievance assistance (`Major_Guide Acceptance.pdf`, `BhoomiSetu_Product_Vision.pdf`).
- **Guide Meeting 1 Pivot (16 Dec 2026) & 10-Page Blueprint:** Broadened into a **generalized, multi-agent, domain-specialized legal and public-record intelligence framework**, with land acquisition & land-record intelligence as the **first validation domain**, and reusable domain adapters enabling future domains (infrastructure tenders, property due diligence, legal case intelligence, government compliance).
- **Accurate Model Positioning:** BhoomiSetu AI is currently an **LLM/SLM-powered framework** orchestrating external foundation models (Amazon Bedrock), OCR, deterministic rules, knowledge graphs, and verification—NOT a newly trained foundation LLM. A "BhoomiSetu SLM" label may only be applied after genuine fine-tuning, versioning, and benchmarking in later stages.

## 3. Problem Statement & Primary Use Case
Public authorities and legal/compliance reviewers receive heterogeneous scanned documents (ownership extracts, sale deeds, survey sketches, mutation proceedings, tax receipts, dispute notices), external notices/news, and spatial records. Generic PDF chatbots summarize text poorly for verification because they lose structured field relationships, deterministic numeric/date/identifier checks, and traceable page-level provenance.

In the flagship **Highway Land Acquisition** scenario, a reviewer inspects a multi-document case file for a parcel to detect:
- Recorded owner vs. sale-deed purchaser mismatches or pending mutations
- Conflicting survey/subdivision/account identifiers
- Land area mismatches between revenue records, sale deeds, and field surveys
- Chronological gaps or unexplained ownership transitions
- Active boundary/litigation notices or missing supporting records
- Supporting external official notices/news and spatial proximity context (later phases)

## 4. Human-in-the-Loop & Safety Boundaries
BhoomiSetu is strictly a **decision-support framework**. It must NEVER independently declare:
- Legal ownership or title validity
- Fraud or criminal liability
- Compensation entitlement
- Tender eligibility or award/rejection
- Environmental illegality

Every output must separate **evidence**, **observations**, **assumptions**, **inferences**, **uncertainty**, and **recommended human-review actions**.

## 5. Permanent Financial & Execution Policies (Updated 2026-12-19)
- **AWS Account Baseline:** AWS Free Plan (`ap-south-1`), **USD 200.00** displayed credits remaining on Console Home, displayed plan expiration **18 June 2027**.
- **Binding Budget Policy:** **USD 120.00** cumulative project cap (Dec 2026 – Jun 2027), **USD 80.00** protected unused reserve, **USD 0.00** out-of-pocket expenditure (see [docs/aws/AWS_FINANCIAL_POLICY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/aws/AWS_FINANCIAL_POLICY.md)).
- **Autonomous Execution Policy:** Routine, reversible engineering work executes autonomously within approved phase boundaries; optional MFA is deferred (see [docs/governance/AUTONOMOUS_DEVELOPMENT_POLICY.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/governance/AUTONOMOUS_DEVELOPMENT_POLICY.md)).

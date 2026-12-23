# BhoomiSetu AI — System Architecture (`docs/ARCHITECTURE.md`)

**Status:** `PROPOSED` (Design baseline from [BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/BhoomiSetu_Comprehensive_Technical_Blueprint_10_Pages.pdf); application code not yet implemented in Phase 0A).

---

## 1. High-Level Layered Architecture

```mermaid
flowchart TB
    subgraph EXP["Experience Layer (Planned: React + TypeScript + Vite + Tailwind)"]
        UI["Case Dashboard & Upload UI"]
        DOCV["Document & Evidence Viewer"]
        GRAPHV["Knowledge Graph (Cytoscape.js) & Timeline"]
        REPORTV["Investigation Brief & Evaluation Metrics"]
    end

    subgraph API["API Layer (Planned: FastAPI + Pydantic)"]
        REST["Versioned REST Endpoints (/v1/cases, /v1/documents, /v1/jobs)"]
        VAL["File Validation, SHA-256 Deduplication & Job Queue"]
    end

    subgraph ORCH["Orchestration Layer (Planned: LangGraph — BRAHMA)"]
        BRAHMA["BRAHMA Central Orchestrator (Bounded State Machine)"]
        STATE["Shared Structured Case State & Execution Log"]
    end

    subgraph INTEL["Intelligence & Adapter Layer (Planned)"]
        DOCA["1. Document Intelligence Agent"]
        ENTA["2. Entity Intelligence Agent"]
        REASA["3. Cross-Doc & Legal Reasoning Agent"]
        TEMPA["4. Temporal Reasoning Agent"]
        CRITIC["7. Verification & Critic Agent"]
        OPT["5. News & 6. Geospatial Agents (Stage C / Optional)"]
        ADAPT["Domain Adapters (land_acquisition, future: tender)"]
        ROUTER["Model Router (Bedrock / Mock) & OCR Adapter (Local / Textract)"]
    end

    subgraph KNOW["Knowledge & Storage Layer (Planned)"]
        PG["PostgreSQL (Cases, Docs, Claims, Findings, Cost Logs)"]
        KG["NetworkX Knowledge Graph (Replaceable Interface)"]
        FS["Private Storage Adapter (Local FS / Amazon S3)"]
    end

    UI & DOCV & GRAPHV & REPORTV --> REST
    REST --> VAL --> BRAHMA
    BRAHMA <--> STATE
    BRAHMA --> DOCA & ENTA & REASA & TEMPA & CRITIC
    BRAHMA -.-> OPT
    DOCA & ENTA & REASA & TEMPA & CRITIC --> ADAPT
    DOCA & REASA & CRITIC --> ROUTER
    VAL --> FS
    BRAHMA --> PG & KG
```

---

## 2. Review 1 (TRL 2–3) Bounded BRAHMA Execution Flow

BRAHMA coordinates deterministic code and bounded LLM invocations through an explicit state graph rather than unconstrained multi-agent chat:

```mermaid
sequenceDiagram
    actor Reviewer as Human Investigator
    participant API as FastAPI (/v1)
    participant BRAHMA as BRAHMA (LangGraph)
    participant DocA as Document Agent
    participant EntA as Entity Agent
    participant Reas as Reasoning & Temporal
    participant Critic as Verification/Critic
    participant DB as Postgres & NetworkX

    Reviewer->>API: Create Case + Upload 5 Documents
    API->>DB: Validate file, compute SHA-256, store raw file
    Reviewer->>API: POST /v1/cases/{id}/analyze
    API->>BRAHMA: Initialize CaseState + Budget/Retry Caps
    BRAHMA->>DocA: Run OCR + Schema Extraction (with provenance)
    DocA-->>BRAHMA: ExtractedFields + Bounding/Page Refs + Confidence
    BRAHMA->>EntA: Normalize & Match Owners, Parcels, Identifiers
    EntA-->>BRAHMA: Canonical Candidates + Graph Edges + Match Uncertainty
    BRAHMA->>DB: Persist Entities, Claims & Graph Edges
    BRAHMA->>Reas: Run Deterministic Area/Owner/Date Checks + LLM Explanation
    Reas-->>BRAHMA: Candidate Discrepancies + Timeline Issues
    BRAHMA->>Critic: Verify Every Finding Against Raw Evidence Refs
    Critic-->>BRAHMA: Supported/Uncertain Status + Disagreements + Review Actions
    BRAHMA->>DB: Persist Verified Findings & Investigation Brief
    API-->>Reviewer: Structured Report, Graph, Evidence & Cost Summary
```

---

## 3. Canonical Data & Knowledge Graph Model

```mermaid
erDiagram
    CASE ||--o{ DOCUMENT : contains
    CASE ||--o{ FINDING : produces
    DOCUMENT ||--o{ CLAIM : yields
    PERSON_OR_ORG ||--o{ CLAIM : subject_of
    LAND_PARCEL ||--o{ CLAIM : refers_to
    PERSON_OR_ORG }o--o{ TRANSACTION : party_to
    TRANSACTION }o--|| LAND_PARCEL : affects
    FINDING }o--|{ DOCUMENT : supported_by_evidence
```

**Core Provenance Contract:**
Every extracted claim stores `source_document_id`, `page`, bounding box / region span (when available), `raw_text`, `normalized_value`, `extraction_method`, `model_version`, `timestamp`, and decomposed confidence (`extraction_confidence`, `entity_match_confidence`, `reasoning_confidence`).

---

## 4. Domain Adapter Isolation Strategy
To avoid hardcoding BhoomiSetu to one Indian state or only land acquisition:
- **Shared Engine (`core/`, `pipelines/`, `knowledge/`):** Generic ingestion, OCR routing, schema validation, entity resolution mechanics, graph storage, LangGraph state orchestration, and Critic evidence checks.
- **Domain Adapter (`adapters/domains/land_acquisition/`):** Defines domain ID, state-specific document vocabularies (`Patta Chitta`, `7/12 Utara`, `RTC Pahani`, `ROR 1-B`, `Khatian`, etc.), canonical extraction schemas, unit conversion tables (Acres, Hectares, Sq. Metres), deterministic discrepancy rules, and review templates.
- **Future Adapters (`infrastructure_tender/`, `property_due_diligence/`):** Plug into the same engine without inheriting land-ownership rules.

---

## 5. AWS & Local-First Infrastructure Architecture

- **Local-First Runtime (Review 1 default):** React (`Vite`), `FastAPI`, `PostgreSQL`, `NetworkX`, and local OCR (`Tesseract`/`PaddleOCR` pending Phase 3A benchmark) run locally at zero cloud compute cost.
- **Selective Opt-In AWS Services (subject to Phase 0B–0C verification):**
  - **Amazon Bedrock:** Managed foundation-model inference behind `ModelRouter` (token-capped, cost-logged, mockable).
  - **Amazon Textract:** Selective OCR/table extraction fallback where local Indic/English OCR underperforms.
  - **Amazon S3:** Private encrypted object storage for uploaded specimens & derived artifacts (with lifecycle rules).
  - **AWS IAM & Budgets / CloudWatch:** Least-privilege roles (`Observer`, `Developer`, `Runtime`), spend alerts, and invocation logs.
- **Explicitly Excluded for MVP:** EC2, RDS, NAT Gateway, Amazon Neptune, OpenSearch, persistent SageMaker endpoints, persistent ECS, and provisioned throughput.

---

## 6. Repository Target Layout (Progressive Creation in Phase 1A+)
Aligned with Section 15 of the governance specification and Page 10 of the technical blueprint:
- `apps/api/` (FastAPI), `apps/web/` (React/Vite/Tailwind)
- `core/` (`orchestrator`, `state`, `contracts`, `model_router`, `configuration`, `security`, `observability`)
- `agents/` (`document`, `entity`, `reasoning`, `legal`, `temporal`, `news`, `geospatial`, `critic`)
- `adapters/` (`domains/`, `providers/`)
- `pipelines/`, `knowledge/`, `rules/`, `sources/`, `datasets/`, `eval/`, `infra/`, `tests/`, `docs/`, `scripts/`
*(Empty future modules will not be pre-created unnecessarily; directories will be added cleanly per phase.)*

## Phase 2A implementation boundary · 23 December 2026

The diagrams above describe the target system. React now calls FastAPI case and research routes. The case and document services use SQLAlchemy transactions with PostgreSQL and a private local provider. The land acquisition adapter defines editable preparation categories. The sandbox reads approved manifest fields and verified original bytes only. Processing and intelligence remain deferred. See the [Phase 2A handbook](handbooks/PHASE_2A_HANDBOOK.md).

## Implemented Phase 2B boundary · 23 December 2026

The local React queue registers stable manifest identities and sends two uploads at a time. FastAPI validates content, journals immutable files and persists each result in its own transaction. Document Library and comparison share case-scoped, version-specific previews. Local PDFium renders selected pages. Human observations use two existing evidence references. Exported snapshots and private version inventories support disposable restore verification. See [the operating guide](handbooks/PHASE_2B_HANDBOOK.md). OCR and cloud adapters remain future work.

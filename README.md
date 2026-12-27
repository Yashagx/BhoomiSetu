# BhoomiSetu AI

### An LLM-Powered, Multi-Agent, Domain-Specialized Legal and Public-Record Intelligence Framework

<p align="left">
  <img src="https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white" />
  <img src="https://img.shields.io/badge/React-Frontend-61DAFB?style=flat-square&logo=react&logoColor=black" />
  <img src="https://img.shields.io/badge/TypeScript-5.x-3178C6?style=flat-square&logo=typescript&logoColor=white" />
  <img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white" />
  <img src="https://img.shields.io/badge/AWS-Cloud%20Architecture-232F3E?style=flat-square&logo=amazonwebservices&logoColor=white" />
  <img src="https://img.shields.io/badge/Architecture-Multi--Agent-8B5CF6?style=flat-square" />
  <img src="https://img.shields.io/badge/Status-Active%20Development-success?style=flat-square" />
</p>

> **From fragmented documents to connected, explainable and verifiable intelligence.**

BhoomiSetu AI is a domain-specialized artificial intelligence framework designed to transform heterogeneous, multilingual and unstructured land records into structured, interconnected and evidence-grounded intelligence.

The framework combines Large Language Models (LLMs), Optical Character Recognition (OCR), multi-agent orchestration, deterministic validation, entity resolution and knowledge graphs to assist in complex document investigations.

Its primary application is land acquisition and public-record analysis, where information is frequently distributed across multiple documents, administrative systems, languages and historical periods.

Every significant finding is designed to remain traceable to its original source, enabling authorized users to independently inspect, validate and review the evidence behind it.

---

## Table of Contents

- [Overview](#overview)
- [The Problem](#the-problem)
- [Why BhoomiSetu AI](#why-bhoomissetu-ai)
- [Beyond Conventional AI Chatbots](#beyond-conventional-ai-chatbots)
- [Core Design Principles](#core-design-principles)
- [System Architecture](#system-architecture)
- [BRAHMA Multi-Agent Framework](#brahma-multi-agent-framework)
- [Intelligence Processing Pipeline](#intelligence-processing-pipeline)
- [Knowledge Graph Architecture](#knowledge-graph-architecture)
- [Evidence and Provenance](#evidence-and-provenance)
- [Discrepancy Detection](#discrepancy-detection)
- [Example Use Case](#example-use-case)
- [Technology Stack](#technology-stack)
- [Data Architecture](#data-architecture)
- [Dataset Engineering](#dataset-engineering)
- [Security and Governance](#security-and-governance)
- [Cloud Architecture](#cloud-architecture)
- [Evaluation Framework](#evaluation-framework)
- [Implementation Status](#implementation-status)
- [Getting Started](#getting-started)
- [Future Scope](#future-scope)

---

## Overview

Land administration involves a complex ecosystem of ownership records, registration documents, revenue receipts, mutation records, acquisition notices and administrative correspondence.

Although many of these records are available digitally, their information often remains disconnected, inconsistent and difficult to interpret collectively.

BhoomiSetu AI addresses this challenge through a structured document intelligence architecture capable of performing contextual analysis across multiple sources.

The framework is designed to:

- Process scanned, handwritten and digitally generated documents.
- Support multilingual regional land records.
- Extract structured information from unstructured documents.
- Identify relationships between individuals, properties and transactions.
- Reconstruct historical ownership and transaction timelines.
- Detect inconsistencies across independent records.
- Associate extracted information with its original evidence.
- Generate explainable investigation reports.
- Support human verification and decision-making.

The system follows an **evidence-first intelligence architecture**, where language models operate within a controlled environment of structured schemas, domain rules, verification mechanisms and traceable evidence.

---

## The Problem

Land and public-record investigations frequently require the manual examination of large collections of documents created by different authorities over several years.

These documents often contain overlapping information presented in different formats, languages and administrative conventions.

### Key Challenges

| Challenge | Description |
|---|---|
| Fragmented information | Relevant information is distributed across multiple independent documents. |
| Multilingual records | Regional languages and scripts introduce extraction and interpretation challenges. |
| Inconsistent identities | The same individual may appear under different spellings, initials or transliterations. |
| Non-standardized formats | Document layouts and terminology vary across states and departments. |
| Historical complexity | Ownership changes, subdivisions and mutations create complex timelines. |
| Measurement inconsistencies | Land areas may be represented using different regional measurement units. |
| Poor document quality | Scanning artifacts, faded text, stamps and handwritten entries affect extraction. |
| Limited traceability | Automatically generated conclusions may lack inspectable supporting evidence. |
| Manual verification overhead | Cross-referencing large document collections requires significant human effort. |

Traditional document management systems primarily organize and retrieve files. Complex investigations additionally require understanding how the information within those files relates to one another.

BhoomiSetu AI is designed to bridge this gap.

---

## Why BhoomiSetu AI?

Consider an infrastructure development project requiring the acquisition of several land parcels.

An investigating officer may need to examine:

- Registered sale deeds.
- Records of Rights (RoR).
- Mutation certificates.
- Patta and Chitta records.
- Revenue payment receipts.
- Survey and subdivision records.
- Encumbrance certificates.
- Land acquisition notifications.
- Compensation-related documents.

Each document may independently appear consistent while containing information that conflicts with another record.

A landowner's name may differ across documents. A survey number may have changed following subdivision. A registered transaction may be absent from subsequent revenue records.

BhoomiSetu AI is designed to identify these relationships and surface discrepancies through a coordinated intelligence pipeline.

### Primary Objectives

1. **Reduce document investigation overhead** through automated extraction and cross-referencing.
2. **Improve information consistency** through normalization and deterministic validation.
3. **Establish traceability** through field-level evidence references.
4. **Identify hidden relationships** through entity resolution and knowledge graphs.
5. **Improve reliability** through independent verification and critic mechanisms.
6. **Preserve human authority** over consequential decisions.

---

## Beyond Conventional AI Chatbots

General-purpose conversational AI systems are capable of summarization, document interpretation and contextual reasoning. However, complex public-record investigations require additional infrastructure for persistent state, controlled execution, domain validation and evidence management.

BhoomiSetu AI introduces these capabilities through a specialized application architecture built around language models.

| Capability | Conventional Chatbot Interaction | BhoomiSetu AI Architecture |
|---|---|---|
| Primary purpose | General-purpose assistance | Domain-specific document investigation |
| Input | Prompts and uploaded context | Managed collections of versioned evidence |
| Processing | Prompt-driven generation | Orchestrated multi-stage execution |
| Knowledge representation | Conversational context | Structured entities and knowledge graphs |
| Information extraction | Natural-language responses | Schema-constrained structured extraction |
| Cross-document analysis | Context-dependent comparisons | Persistent entity and relationship analysis |
| Validation | Primarily model-dependent | Deterministic rules and independent verification |
| Evidence tracking | Varies by implementation | Field-level document and region references |
| Memory | Session or product-dependent | Persistent investigation state |
| Discrepancy detection | Prompt-dependent | Dedicated discrepancy detection pipeline |
| Reproducibility | Depends on configuration | Versioned inputs, execution records and benchmarks |
| Uncertainty handling | Model-generated qualifications | Explicit review states and unresolved claims |
| Output | Conversational response | Structured investigation report |
| Human oversight | User-driven | Integrated review and verification workflow |

### The Fundamental Difference

A conventional chatbot interaction might involve asking:

> Who owns this land according to the uploaded documents?

BhoomiSetu AI approaches the investigation through a sequence of structured questions:

- Which ownership claims appear in each document?
- Which individuals potentially represent the same entity?
- Which document supports each claim?
- When was each record issued?
- Were any parcels subdivided or transferred?
- Are the recorded land areas consistent after normalization?
- Do subsequent records reflect earlier transactions?
- Which claims remain contradictory or unsupported?
- Which findings require human verification?

The resulting output preserves the reasoning-relevant evidence, conflicting claims and unresolved questions for inspection.

BhoomiSetu AI uses existing foundation models as reasoning components within a larger domain-specialized intelligence framework. It does not require training a new foundation model from scratch.

---

## Core Design Principles

### 1. Evidence-First Intelligence

Every material finding should be associated with identifiable source evidence.

The framework prioritizes document-backed claims and explicitly records situations where sufficient evidence is unavailable.

### 2. Separation of Responsibilities

Document preparation, extraction, entity resolution, discrepancy detection, verification and reporting are handled through independent components.

This separation enables individual modules to be evaluated, replaced and improved independently.

### 3. Hybrid Intelligence

The architecture combines probabilistic AI reasoning with deterministic computation.

| AI-Assisted Processing | Deterministic Processing |
|---|---|
| Contextual document understanding | Schema validation |
| Semantic field extraction | Numerical calculations |
| Transliteration interpretation | Date comparisons |
| Entity matching suggestions | Unit conversions |
| Contextual discrepancy interpretation | Identifier validation |
| Report generation | Citation integrity checks |

Operations that can be reliably computed are delegated to conventional software wherever practical.

### 4. Human-in-the-Loop Verification

The system preserves human control over consequential interpretations.

Uncertain matches, contradictory records and insufficiently supported findings are surfaced for review.

### 5. Domain Specialization

Land-record terminology, administrative hierarchies, document structures and validation rules are represented through configurable domain components.

### 6. Provider Independence

External AI, OCR and storage services are accessed through provider interfaces, allowing implementations to evolve without restructuring the entire application.

### 7. Reproducibility

Versioned documents, checksums, structured outputs and execution records support repeatable processing and systematic evaluation.

### 8. Privacy by Design

The architecture emphasizes controlled data access, private storage, minimal external data exposure and explicit authorization for cloud execution.

---

## System Architecture

BhoomiSetu AI follows a modular, layered architecture that separates user interaction, application services, intelligence processing, persistence and infrastructure.

The following diagram represents the target architecture, including components under development.

```mermaid
flowchart TB

    subgraph UI["Presentation Layer"]
        A["React + TypeScript"]
        B["Investigation Workspace"]
        C["Evidence Review"]
        D["Graph and Reports"]
    end

    subgraph API["Application Layer"]
        E["FastAPI REST API"]
        F["Investigation Services"]
        G["Document Management"]
        H["Execution and Budget Control"]
    end

    subgraph AI["Intelligence Layer"]
        I["BRAHMA Orchestrator"]
        J["OCR and Extraction"]
        K["Entity Resolution"]
        L["Knowledge Graph"]
        M["Discrepancy Detection"]
        N["Verification and Critic"]
        O["Report Generation"]
    end

    subgraph DATA["Persistence Layer"]
        P[("PostgreSQL")]
        Q[("Evidence Storage")]
        R[("Execution and Audit Records")]
    end

    subgraph PROVIDERS["External Providers"]
        S["Amazon Bedrock"]
        T["OCR Providers"]
        U["Private Amazon S3"]
    end

    A --> E
    B --> E
    C --> E
    D --> E

    E --> F
    E --> G
    E --> H

    F --> I
    G --> Q
    H --> R

    I --> J
    J --> K
    K --> L
    L --> M
    M --> N
    N --> O

    N -->|Reprocessing required| I

    I --> P
    O --> P
    I --> R

    J -.-> T
    I -.-> S
    Q -.-> U
```

### Architectural Layers

| Layer | Responsibility |
|---|---|
| Presentation | Investigation management, document inspection, evidence review and visualization |
| Application | APIs, business logic, workflow management and validation |
| Orchestration | Agent coordination, execution state and conditional routing |
| Intelligence | Extraction, reasoning, entity resolution and verification |
| Persistence | Structured data, evidence metadata and execution history |
| Infrastructure | Storage, model providers, deployment and monitoring |

---

## BRAHMA Multi-Agent Framework

BRAHMA is the central orchestration component designed to coordinate specialized intelligence agents throughout an investigation.

Each agent operates with a defined responsibility, structured input contract, expected output schema and validation criteria.

The orchestrator manages execution order, shared investigation state, conditional transitions and verification loops.

```mermaid
flowchart TD

    A["Investigation Request"] --> B["BRAHMA Orchestrator"]

    B --> C["Document Intelligence Agent"]
    C --> D["Extraction Agent"]
    D --> E["Entity Resolution Agent"]

    E --> F["Knowledge Graph Agent"]
    F --> G["Discrepancy Agent"]

    G --> H["Critic and Verification Agent"]

    H --> I{"Evidence sufficient?"}

    I -->|Yes| J["Reporting Agent"]
    I -->|Recoverable issue| B
    I -->|Unresolved conflict| K["Human Review"]

    K --> J
    J --> L["Evidence-Grounded Report"]
```

### Specialized Agents

| Agent | Responsibility | Expected Output |
|---|---|---|
| Document Intelligence Agent | Identify document type, language, structure and processing requirements | Document metadata |
| OCR Agent | Extract text and spatial information from scanned documents | Text blocks and coordinates |
| Extraction Agent | Identify domain-specific fields and claims | Structured JSON |
| Normalization Agent | Standardize dates, names, identifiers and measurement units | Normalized claims |
| Entity Resolution Agent | Identify potential matches across records | Entity candidates and match evidence |
| Knowledge Graph Agent | Construct relationships between entities and events | Graph nodes and edges |
| Discrepancy Agent | Identify conflicting, missing or inconsistent information | Structured findings |
| Critic Agent | Evaluate supporting evidence and identify unsupported conclusions | Verification results |
| Reporting Agent | Assemble validated findings into an investigation brief | Evidence-grounded report |

### Orchestration Characteristics

- Stateful workflow execution.
- Schema-constrained inter-agent communication.
- Conditional execution paths.
- Bounded retries and recovery mechanisms.
- Intermediate result persistence.
- Independent component evaluation.
- Human review checkpoints.
- Execution cost monitoring.
- Traceable investigation history.

The architecture allows individual agents to use different models or deterministic implementations according to the complexity of their assigned task.

---

## Intelligence Processing Pipeline

### Stage 1 — Document Ingestion

Documents are organized into investigation-specific collections.

The ingestion layer handles:

- Single and multi-file uploads.
- Document metadata.
- File integrity verification.
- Duplicate identification.
- Document versioning.
- Batch recovery.
- Evidence preservation.

Original documents remain available for subsequent inspection.

### Stage 2 — Document Preparation

The preparation pipeline evaluates document suitability before intelligence processing.

Potential operations include:

- Image quality assessment.
- Orientation detection.
- Noise reduction.
- Document classification.
- Language identification.
- Text-region segmentation.
- OCR readiness assessment.

### Stage 3 — Multilingual OCR

The OCR layer converts scanned documents into machine-readable text while retaining spatial relationships wherever supported.

Target language coverage includes:

| Language | OCR Language Code |
|---|---|
| English | `eng` |
| Tamil | `tam` |
| Kannada | `kan` |
| Marathi | `mar` |
| Telugu | `tel` |
| Bengali | `ben` |

Spatial extraction enables individual fields to be linked back to specific document regions.

### Stage 4 — Structured Information Extraction

Language models interpret extracted text using domain-specific instructions and predefined schemas.

An illustrative extraction output is shown below.

```json
{
  "document_id": "DOC-001",
  "document_type": "RECORD_OF_RIGHTS",
  "language": "English",
  "jurisdiction": {
    "state": "Tamil Nadu",
    "district": "Example District",
    "village": "Example Village"
  },
  "land_parcel": {
    "survey_number": "127/2A",
    "area": {
      "value": 2.5,
      "unit": "acre"
    }
  },
  "recorded_holder": {
    "name": "R. Kumar",
    "relationship": "Recorded landholder"
  },
  "verification_status": "PENDING_REVIEW"
}
```

Extracted information is treated as a document-derived claim until it has been appropriately validated.

### Stage 5 — Normalization

The normalization layer converts heterogeneous representations into comparable formats while preserving their original values.

Examples include:

| Original Representation | Normalized Representation |
|---|---|
| 12/03/2024, using DD/MM/YYYY | `2024-03-12` |
| 2.5 Acres | Approximately `10117.14 m²` |
| S. No. 127/2A | `127/2A` |
| R. KUMAR | `R Kumar` |

Regional measurement conversions require jurisdiction-specific rules and verified conversion factors.

### Stage 6 — Entity Resolution

Entity resolution identifies records that potentially refer to the same real-world person, property or administrative entity.

Matching signals may include:

- Name similarity.
- Transliteration similarity.
- Parent or spouse references.
- Survey identifiers.
- Geographic hierarchy.
- Address similarity.
- Document references.
- Transaction history.
- Temporal consistency.

Potential matches are retained with supporting evidence and review status to reduce incorrect entity merges.

### Stage 7 — Knowledge Graph Construction

Validated and candidate relationships are organized into a connected representation of the investigation.

The graph supports relationship traversal, historical analysis and cross-document reasoning.

### Stage 8 — Discrepancy Detection

Specialized checks compare related claims and identify potential inconsistencies.

Each finding includes its supporting evidence, conflicting values and suggested verification requirements.

### Stage 9 — Independent Verification

The critic layer evaluates generated findings against their supporting records.

Verification checks include:

- Evidence availability.
- Citation validity.
- Numerical consistency.
- Unsupported assertions.
- Contradictory information.
- Missing contextual information.
- Unresolved entity matches.

Failed checks may trigger bounded reprocessing or human review.

### Stage 10 — Investigation Reporting

The reporting layer consolidates the investigation into a structured and reviewable output.

A typical report is designed to include:

- Executive summary.
- Document inventory.
- Extracted facts and claims.
- Entity relationships.
- Historical transaction timeline.
- Identified discrepancies.
- Supporting evidence.
- Unresolved questions.
- Recommended verification steps.

---

## Knowledge Graph Architecture

A knowledge graph provides a connected representation of the individuals, land parcels, documents, transactions and administrative entities involved in an investigation.

This structure enables relationship-based analysis beyond conventional document retrieval.

### Core Node Types

| Node | Description |
|---|---|
| `Person` | Individual referenced in a record |
| `Organization` | Institution, company or administrative body |
| `LandParcel` | Identifiable land parcel or subdivision |
| `Document` | Source record containing evidence |
| `Transaction` | Recorded transfer or related event |
| `Location` | Geographic or administrative jurisdiction |
| `Claim` | Information asserted by a source |
| `Discrepancy` | Identified inconsistency requiring examination |
| `Evidence` | Supporting document region or reference |
| `Investigation` | Logical collection of records and findings |

### Example Relationship Model

```mermaid
flowchart TD

    A["Person A"] -->|Seller in| B["Sale Deed"]
    C["Person B"] -->|Buyer in| B

    B -->|References| D["Land Parcel 127/2A"]

    E["Revenue Record"] -->|References| D
    E -->|Lists holder| A

    F["Mutation Record"] -->|References| D
    F -->|Lists holder| C

    B --> G["Transfer Event"]
    G -->|Concerns| D

    E --> H["Potential Record Mismatch"]
    F --> H
    G --> H

    H --> I["Human Verification"]
```

### Supported Relationship Semantics

```text
REFERENCES
RECORDED_AS_HOLDER
TRANSFERRED_BY
TRANSFERRED_TO
DERIVED_FROM
SUBDIVIDED_FROM
LOCATED_IN
SUPPORTED_BY
CONTRADICTS
POTENTIALLY_SAME_AS
REQUIRES_REVIEW
```

Relationships retain their associated source references and verification states.

A recorded ownership claim represents what a document states. Its presence in the graph does not independently establish legal ownership.

---

## Evidence and Provenance

Field-level provenance is a central component of BhoomiSetu AI.

Every extracted claim should retain sufficient information to identify where it originated, how it was processed and whether it has been verified.

### Provenance Model

```mermaid
flowchart LR

    A["Original Document"] --> B["Page"]
    B --> C["Evidence Region"]
    C --> D["Extracted Claim"]
    D --> E["Finding"]
    E --> F["Report Citation"]
```

### Illustrative Evidence Record

```json
{
  "claim_id": "CLM-0042",
  "field": "land_area",
  "raw_value": "2.50 Acres",
  "normalized_value": {
    "value": 10117.14,
    "unit": "square_meter"
  },
  "source": {
    "document_id": "DOC-001",
    "document_version": 1,
    "page_number": 1,
    "bounding_box": {
      "x": 312,
      "y": 465,
      "width": 180,
      "height": 42
    }
  },
  "extraction_method": "OCR_LLM",
  "verification_status": "PENDING_REVIEW"
}
```

### Benefits

- Direct navigation from findings to original evidence.
- Independent verification of extracted information.
- Identification of extraction and interpretation errors.
- Improved auditability.
- Reduced risk of unsupported generated claims.
- Reprocessing when extraction models change.

---

## Discrepancy Detection

BhoomiSetu AI is designed to identify discrepancies through a combination of deterministic checks, relationship analysis and contextual reasoning.

### Discrepancy Categories

| Category | Example |
|---|---|
| Identity mismatch | Different names associated with the same parcel |
| Area mismatch | Conflicting land measurements |
| Survey number mismatch | Inconsistent parcel identifiers |
| Temporal inconsistency | Events recorded in an unexpected chronological sequence |
| Ownership record mismatch | Different recorded holders across related documents |
| Mutation gap | A transaction has no corresponding mutation record in the supplied collection |
| Duplicate reference | The same transaction appears multiple times |
| Relationship inconsistency | Conflicting parent or spouse information |
| Missing evidence | A material claim lacks supporting documentation |
| Subdivision inconsistency | Recorded subdivisions do not reconcile with the parent parcel |
| Geographic mismatch | Conflicting village, district or jurisdiction information |

### Illustrative Finding

```json
{
  "finding_id": "FND-001",
  "type": "LAND_AREA_MISMATCH",
  "review_priority": "HIGH",
  "entity": "PARCEL-127-2A",
  "observations": [
    {
      "document_id": "DOC-001",
      "area_acres": 2.5
    },
    {
      "document_id": "DOC-004",
      "area_acres": 2.8
    }
  ],
  "difference": {
    "value": 0.3,
    "unit": "acre"
  },
  "evidence_references": [
    "CLM-0042",
    "CLM-0091"
  ],
  "status": "REQUIRES_HUMAN_REVIEW",
  "recommended_action": "Verify survey history and subdivision records."
}
```

A discrepancy indicates a condition requiring examination. It does not automatically establish wrongdoing, fraud or invalidity.

---

## Example Use Case

### Highway Land Acquisition Investigation

Consider a proposed highway expansion requiring the acquisition of a land parcel identified as Survey No. `127/2A`.

An authorized officer receives five documents.

| Document | Recorded Holder | Area | Year |
|---|---|---:|---:|
| Revenue Record | R. Kumar | 2.50 acres | 2018 |
| Sale Deed | Ravi Kumar → S. Rajan | 2.50 acres | 2020 |
| Mutation Certificate | S. Rajan | 2.50 acres | 2021 |
| Revenue Receipt | R. Kumar | 2.80 acres | 2023 |
| Acquisition Notice | S. Rajan | 2.50 acres | 2024 |

### Investigation Workflow

```mermaid
flowchart TD

    A["Five Source Documents"] --> B["Extract Recorded Claims"]
    B --> C["Normalize Names and Measurements"]
    C --> D["Resolve Candidate Entities"]
    D --> E["Construct Transaction Timeline"]

    E --> F["Compare Recorded Holders"]
    E --> G["Compare Land Areas"]
    E --> H["Check Latest Records"]

    F --> I["Potential Identity or Record Mismatch"]
    G --> J["0.30 Acre Difference"]
    H --> K["Possible Outdated Revenue Entry"]

    I --> L["Evidence Verification"]
    J --> L
    K --> L

    L --> M["Investigation Brief"]
    M --> N["Authorized Human Review"]
```

### Expected Findings

- A potential identity match between `R. Kumar` and `Ravi Kumar`.
- A recorded transfer involving `S. Rajan` in 2020.
- A subsequent mutation record listing `S. Rajan`.
- A later revenue receipt continuing to reference the earlier holder.
- A land-area difference of `0.30 acres`.
- A requirement to verify updated survey and revenue records.

### Expected Outcome

The investigating officer receives a consolidated briefing containing the identified inconsistencies, relevant document references and unresolved questions.

The officer can directly inspect the supporting evidence before proceeding with any administrative decision.

*This example uses fictional records to illustrate the intended processing workflow.*

---

## Technology Stack

### Application and Data Infrastructure

| Technology | Purpose |
|---|---|
| Python 3.13 | Backend services and intelligence processing |
| FastAPI | REST API development |
| Pydantic | Data contracts and schema validation |
| SQLAlchemy 2.x | Object-relational mapping |
| Alembic | Database migrations |
| PostgreSQL 16 | Persistent relational storage |
| Psycopg 3 | PostgreSQL connectivity |
| React | Interactive user interface |
| TypeScript | Type-safe frontend development |
| Vite | Frontend development and production builds |
| Tailwind CSS | Responsive interface styling |
| PowerShell | Local development automation |

### AI and Intelligence Architecture

| Technology | Intended Purpose |
|---|---|
| Large Language Models | Contextual understanding and structured extraction |
| Small Language Models | Resource-efficient specialized processing |
| LangGraph | Stateful multi-agent orchestration |
| Tesseract OCR | Local multilingual text extraction |
| PyTesseract | Python OCR integration |
| Amazon Bedrock | Managed foundation model inference |
| Knowledge Graphs | Relationship representation and traversal |
| JSON Schema | Structured model output validation |
| Deterministic Python Services | Numerical, temporal and domain-specific validation |

### Infrastructure and Quality Assurance

| Technology | Purpose |
|---|---|
| Amazon S3 | Planned private document storage |
| AWS IAM | Planned cloud access management |
| SHA-256 | Document integrity verification |
| Pytest | Backend automated testing |
| Ruff | Python linting and code quality |
| Git | Source control |
| npm | Frontend dependency and script management |

---

## Data Architecture

BhoomiSetu AI maintains a clear separation between source evidence, extracted claims, resolved entities and generated findings.

This separation allows individual processing stages to be repeated without losing the original information.

### Logical Data Model

```mermaid
erDiagram

    INVESTIGATION ||--o{ DOCUMENT : contains
    DOCUMENT ||--o{ DOCUMENT_VERSION : maintains
    DOCUMENT_VERSION ||--o{ EVIDENCE_REGION : contains
    EVIDENCE_REGION ||--o{ CLAIM : supports

    INVESTIGATION ||--o{ ENTITY : identifies
    ENTITY ||--o{ CLAIM : associated_with

    ENTITY ||--o{ RELATIONSHIP : participates_in

    INVESTIGATION ||--o{ FINDING : produces
    FINDING }o--o{ CLAIM : references

    INVESTIGATION ||--o{ REPORT : generates
    REPORT }o--o{ FINDING : includes

    INVESTIGATION ||--o{ EXECUTION : tracks
    EXECUTION ||--o{ LEDGER_ENTRY : records
```

*The diagram represents the logical target model. Physical database tables evolve through versioned migrations.*

### Persistence Strategy

- Relational storage for structured investigation data.
- Versioned storage for original documents.
- Dedicated evidence references for extracted claims.
- Independent verification states.
- Transactional execution and financial records.
- Controlled schema evolution through Alembic.
- Separation of development and testing databases.

### Document Lifecycle

```mermaid
stateDiagram-v2

    [*] --> Uploaded
    Uploaded --> IntegrityChecked
    IntegrityChecked --> Prepared
    Prepared --> Extracted
    Extracted --> Normalized
    Normalized --> Analyzed
    Analyzed --> PendingReview
    PendingReview --> Verified
    PendingReview --> Reprocessing
    Reprocessing --> Prepared
    Verified --> Reported
    Reported --> [*]
```

---

## Dataset Engineering

The initial dataset consists of synthetic land records designed to represent heterogeneous document formats, regional differences and controlled inconsistencies.

Synthetic records allow repeatable experimentation without requiring the exposure of real individuals' sensitive land information.

### Dataset Overview

| Attribute | Value |
|---|---|
| Documents | 25 |
| Geographic coverage | 5 Indian states |
| Investigation cases | 5 fictional cases |
| Source format | PNG |
| Cached previews | 25 WEBP thumbnails |
| Integrity verification | 25/25 SHA-256 matches |
| Annotation scaffolds | 25 |
| Human-verified annotations | 0 |
| Candidate discrepancies | 9 |
| Canonical manifest | `v1.0.0` |

### Geographic Coverage

| State | Primary Regional Language |
|---|---|
| Tamil Nadu | Tamil |
| Karnataka | Kannada |
| Maharashtra | Marathi |
| Telangana / Andhra Pradesh* | Telugu |
| West Bengal | Bengali |

*\*The canonical dataset manifest determines the exact Telugu-language jurisdiction represented in the dataset.*

### Dataset Management

The dataset architecture supports:

- Canonical document identifiers.
- SHA-256 integrity checks.
- Versioned manifests.
- Document-level metadata.
- Case-based grouping.
- Annotation scaffolds.
- Candidate discrepancy registration.
- Controlled dataset replay.
- Independent ground-truth verification.

### Dataset Philosophy

Synthetic records provide a controlled environment for validating extraction, entity resolution and discrepancy detection.

Performance on synthetic data alone is insufficient to establish production readiness. Broader evaluation requires independently annotated records, unseen document layouts and appropriately authorized real-world datasets.

---

## Security and Governance

Land and public records may contain personally identifiable information, financial information and sensitive administrative details.

BhoomiSetu AI incorporates security and governance considerations throughout its architecture.

### Security Controls

| Control | Purpose |
|---|---|
| Document checksums | Detect unintended changes to source evidence |
| Versioned evidence | Preserve historical document states |
| Least-privilege database access | Restrict application-level database permissions |
| Parameterized database access | Reduce injection risks |
| Isolated environments | Separate development and testing data |
| Private cloud storage | Prevent unintended public document exposure |
| Controlled provider access | Restrict external processing |
| Audit records | Support investigation traceability |
| Human verification | Preserve accountability for consequential decisions |

Some controls form part of the target cloud and production architecture.

### AI-Specific Safeguards

The intelligence pipeline is designed around the following safeguards:

- Treat document contents as untrusted input.
- Separate extracted document text from system instructions.
- Restrict agent access to explicitly permitted tools.
- Validate generated outputs against predefined schemas.
- Reject unsupported evidence references.
- Preserve contradictory claims.
- Avoid forced entity resolution.
- Apply bounded execution and retry limits.
- Escalate unresolved findings to human reviewers.
- Record model and processing configuration for evaluation.

### Decision-Support Boundaries

BhoomiSetu AI assists authorized users with evidence analysis and investigation.

The framework does not independently determine:

- Legal ownership or title validity.
- Fraud or criminal liability.
- Compensation entitlement.
- Dispute resolution outcomes.
- Land acquisition eligibility.
- Tender eligibility.
- Environmental illegality.
- Final administrative or judicial decisions.

Responsibility for consequential decisions remains with appropriately authorized individuals and institutions.

---

## Cloud Architecture

BhoomiSetu AI follows a local-first development approach with a provider-independent path toward cloud deployment.

```mermaid
flowchart TB

    A["User Interface"] --> B["FastAPI Application"]

    B --> C["Provider Abstraction Layer"]
    B --> D[("PostgreSQL")]

    C --> E["Storage Provider"]
    C --> F["OCR Provider"]
    C --> G["LLM Provider"]

    E --> H["Local Storage"]
    E -.-> I["Private Amazon S3"]

    F --> J["Local OCR"]
    F -.-> K["Managed OCR"]

    G --> L["Mock or Local Model"]
    G -.-> M["Amazon Bedrock"]

    N["Execution Policy"] --> C
    O["Financial Ledger"] --> N
    P["Access Control"] --> N
```

### Provider Abstraction

| Interface | Local Implementation | Planned Cloud Implementation |
|---|---|---|
| Storage | `LocalStorage` | Private Amazon S3 |
| OCR | `MockOCR` / local OCR | Managed OCR provider |
| Language Model | `MockLLM` / local model | Amazon Bedrock |
| Database | Local PostgreSQL | Managed PostgreSQL |
| Monitoring | Application logs | Centralized monitoring |

### Cloud Cost Governance

The architecture includes a transactional financial ledger designed to control external service expenditure.

Core mechanisms include:

- Configurable execution budgets.
- Protected financial reserves.
- Threshold-based execution suspension.
- Transactional cost reservations.
- Concurrent execution protection.
- Estimated and actual usage tracking.
- Explicit cloud execution controls.

The financial ledger uses database-level transaction locking to coordinate concurrent budget operations.

External model execution remains independently configurable, allowing local development and testing without mandatory cloud expenditure.

---

## Evaluation Framework

BhoomiSetu AI is designed to support measurable component-level and end-to-end evaluation.

### Evaluation Metrics

| Component | Metrics |
|---|---|
| OCR | Character Error Rate, Word Error Rate |
| Field extraction | Precision, Recall, F1-score, Exact Match |
| Entity resolution | Pairwise Precision, Recall, F1-score |
| Knowledge graph | Node accuracy, relationship precision and recall |
| Discrepancy detection | Precision, Recall, F1-score, false-positive rate |
| Evidence attribution | Citation accuracy and evidence coverage |
| Report generation | Factual consistency and unsupported claim rate |
| System performance | Processing latency and throughput |
| Operational efficiency | Cost per document and investigation |
| Reliability | Failure recovery and execution success rate |

### Comparative Evaluation

The evaluation framework is intended to compare multiple approaches using equivalent input documents and independently verified reference annotations.

| Configuration | Description |
|---|---|
| Baseline A | OCR and deterministic rules |
| Baseline B | Single-pass LLM extraction |
| Baseline C | Retrieval-augmented LLM analysis |
| Baseline D | Multi-agent processing without independent verification |
| BhoomiSetu AI | Multi-agent processing with domain rules, knowledge graphs and evidence verification |

### Key Evaluation Questions

- Does domain-specific extraction improve field accuracy?
- Does entity resolution improve cross-document consistency?
- Can knowledge graphs identify relationships missed by direct prompting?
- Does independent verification reduce unsupported findings?
- How does multilingual processing affect extraction quality?
- What accuracy improvements justify additional processing costs?
- Can investigation outputs be reproduced and independently inspected?

Benchmark results should be reported against explicitly defined datasets, model versions and evaluation configurations.

---

## Implementation Status

The project follows a phased development architecture, with each phase introducing independently testable functionality.

The following status reflects the documented implementation baseline through Phase 2B.

| Phase | Component | Status |
|---|---|---|
| 0A | Architecture and system planning | ✅ Completed |
| 1A | Local application foundation | ✅ Completed |
| 1B | Dataset engineering and research workspace | ✅ Completed |
| 1C | PostgreSQL persistence and financial ledger | ✅ Completed |
| 2A | Investigation management and document ingestion | ✅ Completed |
| 2B | Document library, versioning and evidence management | ✅ Completed |
| 2C | Private cloud storage integration | 📋 Planned |
| 3A–3C | OCR and structured extraction | 📋 Planned |
| 4A–4C | Multi-agent orchestration and entity intelligence | 📋 Planned |
| 5A–5C | Graph intelligence, discrepancy detection and reporting | 📋 Planned |
| 6A | Benchmarking and evaluation | 📋 Planned |

### Implemented Capabilities

#### Application Foundation

- [x] FastAPI backend.
- [x] React and TypeScript frontend.
- [x] Provider abstraction interfaces.
- [x] Local development automation.
- [x] System status monitoring.

#### Dataset Management

- [x] Versioned dataset manifest.
- [x] Document integrity verification.
- [x] Dataset explorer.
- [x] Annotation review interface.
- [x] Cached document thumbnails.
- [x] Controlled research dataset replay.

#### Database and Persistence

- [x] PostgreSQL integration.
- [x] SQLAlchemy ORM models.
- [x] Alembic migrations.
- [x] Idempotent dataset synchronization.
- [x] Transactional financial ledger.
- [x] Isolated development and testing environments.

#### Investigations and Evidence

- [x] Investigation creation and management.
- [x] Single and multi-document ingestion.
- [x] Recoverable upload batches.
- [x] Document version management.
- [x] Local document library.
- [x] Manual evidence-region selection.
- [x] Document integrity checks.
- [x] Coordinated backups.

#### Intelligence Roadmap

- [ ] Multilingual OCR integration.
- [ ] Schema-constrained LLM extraction.
- [ ] BRAHMA orchestration.
- [ ] Cross-document entity resolution.
- [ ] Knowledge graph construction.
- [ ] Automated discrepancy detection.
- [ ] Independent critic and verification loops.
- [ ] Evidence-grounded report generation.
- [ ] Comparative evaluation benchmarks.

For the latest implementation details, refer to [Implementation Status](docs/IMPLEMENTATION_STATUS.md) and [Current State](docs/CURRENT_STATE.md).

---

## Getting Started

### Prerequisites

| Dependency | Baseline Version |
|---|---|
| Python | 3.13.2 |
| Node.js | 22.20.0 |
| npm | 9.9.4 |
| PostgreSQL | 16.11 |
| Git | 2.46+ |
| PowerShell | 5.1+ |

### Local Environment

The existing development environment uses the following configuration.

| Service | Address |
|---|---|
| Frontend | `http://127.0.0.1:5173` |
| Backend | `http://127.0.0.1:8000` |
| API Documentation | `http://127.0.0.1:8000/docs` |
| PostgreSQL | `127.0.0.1:5433` |
| Development Database | `bhoomisetu_dev` |
| Testing Database | `bhoomisetu_test` |

### 1. Create a Python Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install Backend Dependencies

Use the backend dependency manifest included in the repository.

For a requirements-based installation, run the following from the directory containing `requirements.txt`.

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3. Configure PostgreSQL

Configure the local PostgreSQL instance with separate development and testing databases.

```text
Host: 127.0.0.1
Port: 5433
Development Database: bhoomisetu_dev
Testing Database: bhoomisetu_test
Application Role: bhoomisetu_app
```

Store database credentials in the appropriate local environment configuration.

Never commit credentials, private keys or production connection strings to source control.

### 4. Apply Database Migrations

From the directory containing the Alembic configuration, using the appropriate migration credentials:

```powershell
alembic upgrade head
```

### 5. Install Frontend Dependencies

From the frontend package directory:

```powershell
npm install
```

### 6. Start Local Services

Use the existing PowerShell development scripts in the [`scripts/`](scripts/) directory to initialize the configured backend and frontend services.

For environment-specific startup and recovery instructions, refer to [Session Recovery](docs/SESSION_RECOVERY.md).

### 7. Run Quality Checks

Backend checks:

```powershell
python -m pytest
python -m ruff check .
```

Frontend production build:

```powershell
npm run build
```

Run these commands from their respective package directories with the appropriate test configuration.

### Optional Intelligence Dependencies

The planned local OCR integration requires:

- Tesseract OCR.
- PyTesseract.
- English language data.
- Tamil language data.
- Kannada language data.
- Marathi language data.
- Telugu language data.
- Bengali language data.

Cloud credentials are unnecessary for development workflows that use local and mock providers exclusively.

---

## Documentation

| Document | Description |
|---|---|
| [Project Context](docs/PROJECT_CONTEXT.md) | Domain background and system objectives |
| [Architecture](docs/ARCHITECTURE.md) | Software and infrastructure architecture |
| [Current State](docs/CURRENT_STATE.md) | Latest development checkpoint |
| [Master Roadmap](docs/MASTER_ROADMAP.md) | Phased development roadmap |
| [Implementation Status](docs/IMPLEMENTATION_STATUS.md) | Component-level implementation tracking |
| [Requirements Traceability](docs/REQUIREMENTS_TRACEABILITY.md) | Functional and non-functional requirements |
| [Dataset Register](docs/DATASET_REGISTER.md) | Dataset inventory and observed anomalies |
| [Research Evaluation](docs/RESEARCH_EVALUATION.md) | Evaluation methodology and benchmarks |
| [AWS Resource Register](docs/AWS_RESOURCE_REGISTER.md) | Cloud infrastructure inventory |
| [AWS Cost Tracker](docs/AWS_COST_TRACKER.md) | Cost monitoring and execution controls |
| [Session Recovery](docs/SESSION_RECOVERY.md) | Environment initialization and recovery |
| [Phase Handover](docs/PHASE_HANDOVER.md) | Latest implementation handover |

---

## Future Scope

The core architecture is designed to support additional document-intensive domains through configurable domain schemas, extraction rules, entity definitions and validation policies.

### Domain Expansion

| Domain | Potential Application |
|---|---|
| Land Acquisition | Parcel investigation and acquisition record reconciliation |
| Property Due Diligence | Historical transaction and document consistency analysis |
| Infrastructure Development | Project-related document intelligence |
| Public Procurement | Tender document comparison and relationship analysis |
| Revenue Administration | Revenue record reconciliation |
| Legal Document Intelligence | Case-document organization and evidence mapping |
| Environmental Compliance | Permit and supporting-document consistency checks |
| Financial Due Diligence | Document-backed transaction and entity analysis |

### Technical Extensions

- Vision-language model integration.
- Advanced handwritten document recognition.
- Multimodal document understanding.
- Temporal knowledge graphs.
- Geographic Information System integration.
- Cadastral map interpretation.
- Graph-based retrieval-augmented generation.
- Specialized small language models.
- Confidence calibration.
- Active learning through reviewer feedback.
- Privacy-preserving inference.
- Distributed investigation processing.
- Automated multilingual report generation.
- Model-independent benchmarking.
- Enterprise access control and audit integration.

---

## Design Philosophy

BhoomiSetu AI is built around a fundamental principle:

**The reliability of an intelligence system depends on its ability to demonstrate the evidence supporting its findings, acknowledge uncertainty and enable independent verification.**

Language models provide contextual understanding.

Deterministic services provide computational consistency.

Knowledge graphs provide connected understanding.

Evidence provenance provides traceability.

Independent verification provides an additional reliability mechanism.

Human oversight provides accountability.

Together, these components establish a foundation for transparent, scalable and responsible document intelligence.

---

<p align="center">
  <strong>BhoomiSetu AI</strong>
  <br/>
  Connecting Records. Resolving Relationships. Grounding Intelligence in Evidence.
</p>

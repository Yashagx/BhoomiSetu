# Entity Relationship Diagrams (`docs/architecture/ENTITY_RELATIONSHIP_DIAGRAM.md`)

Separated by module for clarity. All diagrams reflect the actual implemented SQLAlchemy 2.x + Alembic schema (`phase1c_initial_relational_schema`).

## Module A — Research Dataset Registry (Isolated)
```mermaid
erDiagram
    DATASET_VERSIONS ||--o{ DATASET_CASES : contains
    DATASET_VERSIONS ||--o{ DATASET_DOCUMENTS : catalogs
    DATASET_CASES ||--o{ DATASET_DOCUMENTS : groups
```

## Modules B, C & D — Operational Cases, Documents, Entities & Parcels
```mermaid
erDiagram
    INVESTIGATION_CASES ||--o{ DOCUMENTS : owns
    DOCUMENTS ||--o{ DOCUMENT_VERSIONS : versions
    DOCUMENT_VERSIONS ||--o{ DOCUMENT_PAGES : pages
    INVESTIGATION_CASES ||--o{ ENTITIES : tracks
    ENTITIES ||--o{ ENTITY_ALIASES : aliases
    ENTITIES ||--o| LAND_PARCELS : specializes
    ENTITIES ||--o{ ENTITY_RELATIONSHIPS : source
    ENTITIES ||--o{ ENTITY_RELATIONSHIPS : target
```

## Modules E & F — Claims, Evidence Provenance & Findings
```mermaid
erDiagram
    INVESTIGATION_CASES ||--o{ CLAIMS : holds
    ENTITIES ||--o{ CLAIMS : subject
    CLAIMS ||--o{ CLAIM_EVIDENCE_LINKS : linked
    EVIDENCE_REFERENCES ||--o{ CLAIM_EVIDENCE_LINKS : supports_or_contradicts
    DOCUMENT_VERSIONS ||--o{ EVIDENCE_REFERENCES : source_of
    INVESTIGATION_CASES ||--o{ FINDINGS : emits
    FINDINGS ||--o{ FINDING_EVIDENCE_LINKS : backed_by
    EVIDENCE_REFERENCES ||--o{ FINDING_EVIDENCE_LINKS : evidence
    FINDINGS ||--o{ VERIFICATION_RESULTS : audited_by
```

## Modules G, H & I — Execution, Financial Ledger & Audit
```mermaid
erDiagram
    INVESTIGATION_CASES ||--o{ PROCESSING_JOBS : executes
    PROCESSING_JOBS ||--o{ AGENT_EXECUTIONS : runs
    PROCESSING_JOBS ||--o{ AWS_USAGE_LEDGER : tracks_cost
    AGENT_EXECUTIONS ||--o{ AWS_USAGE_LEDGER : invokes
    FINANCIAL_BUDGET_STATE ||--o{ AWS_USAGE_LEDGER : bounds
```

## Phase 2B · 23 December 2026

Single head `48ac695e0a1e` follows `36a0bb7501d3`. There are 28 application tables plus Alembic. Case → batches → item outcomes. Case → documents → versions → pages. A human observation references two evidence records scoped to the case, each pointing to a specific version and page. [Technical handbook](../handbooks/PHASE_2B_HANDBOOK.md).

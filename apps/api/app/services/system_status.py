"""Service functions deriving live, truthful system status and capabilities."""

from __future__ import annotations

from app.schemas.system import (
    CapabilitiesResponse,
    CapabilityItem,
    ComponentReadiness,
    ReadinessResponse,
    SystemStatusResponse,
)

from core.configuration.settings import Settings
from core.db.session import probe_database


def check_local_storage_available(settings: Settings) -> tuple[bool, str]:
    if settings.STORAGE_PROVIDER != "local":
        return False, "Cloud storage provider is deferred to Phase 2C."
    try:
        path = settings.resolved_storage_path()
        path.mkdir(parents=True, exist_ok=True)
        return path.is_dir(), "Local sandboxed storage directory is writable."
    except OSError as exc:
        return False, f"Local storage error: {exc.__class__.__name__}"


def build_readiness(settings: Settings) -> ReadinessResponse:
    storage_ok, storage_detail = check_local_storage_available(settings)
    db_state, db_rev, db_detail = probe_database(
        settings.DATABASE_URL,
        expected_revision=settings.EXPECTED_SCHEMA_REVISION,
    )
    components = [
        ComponentReadiness(
            name="api_server",
            status="ready",
            detail="FastAPI backend online and accepting local requests.",
        ),
        ComponentReadiness(
            name="local_storage",
            status="ready" if storage_ok else "unavailable",
            detail=storage_detail,
        ),
        ComponentReadiness(
            name="llm_provider",
            status="mock" if settings.LLM_PROVIDER == "mock" else "unavailable",
            detail=(
                "Deterministic MockLLMProvider active ($0.00). Real Bedrock deferred to Phase 3B."
                if settings.LLM_PROVIDER == "mock"
                else "Configured LLM provider not implemented in Phase 1A."
            ),
        ),
        ComponentReadiness(
            name="ocr_provider",
            status="mock" if settings.OCR_PROVIDER == "mock" else "unavailable",
            detail=(
                "Deterministic MockOCRProvider active ($0.00). Multilingual OCR benchmark planned Phase 3A."
                if settings.OCR_PROVIDER == "mock"
                else "Configured OCR provider not implemented in Phase 1A."
            ),
        ),
        ComponentReadiness(
            name="database",
            status="ready" if db_state == "connected" else ("not_configured" if db_state == "not_configured" else "unavailable"),
            detail=f"{db_detail}" + (f" (rev {db_rev})" if db_rev else ""),
        ),
        ComponentReadiness(
            name="aws_execution",
            status="disabled" if not settings.AWS_EXECUTION_ENABLED else "unavailable",
            detail=(
                "AWS execution disabled by default (AWS_EXECUTION_ENABLED=false; $0.00 spend)."
                if not settings.AWS_EXECUTION_ENABLED
                else "Cloud integrations not implemented in Phase 1A."
            ),
        ),
    ]
    return ReadinessResponse(
        ready=storage_ok,
        environment=settings.APP_ENV,
        components=components,
    )


def build_system_status(settings: Settings, request_id: str) -> SystemStatusResponse:
    storage_ok, _ = check_local_storage_available(settings)
    db_state, _, _ = probe_database(
        settings.DATABASE_URL,
        expected_revision=settings.EXPECTED_SCHEMA_REVISION,
    )
    db_status = "connected" if db_state == "connected" else ("not_configured" if db_state == "not_configured" else "unavailable")
    return SystemStatusResponse(
        application=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        backend="online",
        aws_execution=settings.AWS_EXECUTION_ENABLED,
        aws_region=settings.AWS_REGION,
        aws_project_budget_usd=settings.AWS_PROJECT_BUDGET_USD,
        aws_protected_reserve_usd=settings.AWS_PROTECTED_RESERVE_USD,
        aws_out_of_pocket_allowed=settings.AWS_OUT_OF_POCKET_ALLOWED,
        llm_provider=settings.LLM_PROVIDER,
        ocr_provider=settings.OCR_PROVIDER,
        storage_provider=settings.STORAGE_PROVIDER,
        storage_available=storage_ok,
        database_status=db_status,
        request_id=request_id,
    )


def build_capabilities(settings: Settings) -> CapabilitiesResponse:
    return CapabilitiesResponse(
        application=settings.APP_NAME,
        version=settings.APP_VERSION,
        phase="2A",
        capabilities=[
            CapabilityItem(
                id="platform_foundation",
                label="API, Configuration & Provider Contracts",
                status="implemented",
                phase="1A",
                description="FastAPI REST foundation, typed settings, request IDs, CORS, and provider interfaces.",
            ),
            CapabilityItem(
                id="local_storage",
                label="Sandboxed Local File Storage",
                status="implemented",
                phase="1A",
                description="Path-traversal-safe local storage adapter with SHA-256 checksums.",
            ),
            CapabilityItem(
                id="llm_mock",
                label="Deterministic Mock LLM Provider",
                status="mock",
                phase="1A",
                description="Placeholder provider for local testing at $0.00 cost; no real model invoked.",
            ),
            CapabilityItem(
                id="ocr_mock",
                label="Deterministic Mock OCR Provider",
                status="mock",
                phase="1A",
                description="Placeholder provider for local testing at $0.00 cost; no real OCR executed.",
            ),
            CapabilityItem(
                id="dataset_ground_truth",
                label="Ground-Truth Annotations",
                status="planned",
                phase="1B",
                description="Isolated evaluation labels for the 25 approved synthetic records.",
            ),
            CapabilityItem(
                id="database_schema",
                label="PostgreSQL & Usage Ledger",
                status="implemented",
                phase="1C",
                description="26 normalized SQLAlchemy models, Alembic migrations, restricted roles, and atomic aws_usage_ledger.",
            ),
            CapabilityItem(
                id="case_management",
                label="Cases & Document Upload",
                status="implemented",
                phase="2A",
                description="Case CRUD, file upload validation, and SHA-256 deduplication.",
            ),
            CapabilityItem(
                id="s3_storage",
                label="Private Amazon S3 Adapter",
                status="planned",
                phase="2C",
                description="Encrypted private object storage behind StorageProvider.",
            ),
            CapabilityItem(
                id="multilingual_ocr",
                label="Multilingual OCR Pipeline",
                status="planned",
                phase="3A",
                description="Tesseract/PaddleOCR/Indic benchmark + selective English Textract fallback.",
            ),
            CapabilityItem(
                id="bedrock_router",
                label="Amazon Bedrock & CostGuard",
                status="planned",
                phase="3B",
                description="Token-capped Bedrock integration with pre-flight $110 suspension gate.",
            ),
            CapabilityItem(
                id="document_entity_graph",
                label="Document, Entity & Knowledge Graph",
                status="planned",
                phase="3C–4B",
                description="Structured extraction with provenance, entity resolution, and Cytoscape graph.",
            ),
            CapabilityItem(
                id="discrepancy_temporal",
                label="Discrepancy & Temporal Reasoning",
                status="planned",
                phase="4C–4D",
                description="Deterministic numeric/date/ID checks paired with semantic explanations.",
            ),
            CapabilityItem(
                id="brahma_critic_reports",
                label="BRAHMA Orchestrator, Critic & Reports",
                status="planned",
                phase="5A–5C",
                description="Bounded LangGraph flow, evidence verification, and investigation briefs.",
            ),
            CapabilityItem(
                id="news_geo_legal",
                label="News, Geospatial & Legal Agents",
                status="deferred",
                phase="Stage C",
                description="Official-source retrieval, CRS-aware maps, and versioned legal rules.",
            ),
        ],
        notes=[
            "Operational cases require PostgreSQL. Research replay requires research mode.",
            "Local operation requires no cloud credentials.",
            "BhoomiSetu AI is decision support and never determines legal title, fraud, or entitlement.",
        ],
    )

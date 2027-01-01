"""Service functions deriving live, truthful system status and institutional capabilities."""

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
        return False, "Cloud object storage provider is not enabled in local mode."
    try:
        path = settings.resolved_storage_path()
        path.mkdir(parents=True, exist_ok=True)
        return path.is_dir(), "Local evidence storage directory is writable."
    except OSError as exc:
        return False, f"Local storage error: {exc.__class__.__name__}"


def build_readiness(settings: Settings) -> ReadinessResponse:
    storage_ok, storage_detail = check_local_storage_available(settings)
    db_state, db_rev, db_detail = probe_database(
        settings.DATABASE_URL,
        expected_revision=settings.EXPECTED_SCHEMA_REVISION,
    )
    llm_status = (
        "ready"
        if settings.LLM_PROVIDER in {"llamacpp", "ollama"}
        else ("mock" if settings.LLM_PROVIDER == "mock" else "disabled")
    )
    llm_detail = (
        f"Local model provider configured ({settings.LLM_PROVIDER}; cloud fallback disabled)."
        if settings.LLM_PROVIDER in {"llamacpp", "ollama"}
        else (
            "Deterministic local mock provider active ($0.00 cost)."
            if settings.LLM_PROVIDER == "mock"
            else "Configured cloud model provider disabled in local mode."
        )
    )
    ocr_status = (
        "ready"
        if settings.OCR_PROVIDER == "tesseract"
        else ("mock" if settings.OCR_PROVIDER == "mock" else "unavailable")
    )
    ocr_detail = (
        "Local Tesseract multilingual OCR engine configured (EN/TA/KN/MR/TE/BN)."
        if settings.OCR_PROVIDER == "tesseract"
        else "Deterministic mock OCR provider active ($0.00 cost)."
    )
    components = [
        ComponentReadiness(
            name="api_server",
            status="ready",
            detail="Application API online and accepting local requests.",
        ),
        ComponentReadiness(
            name="local_storage",
            status="ready" if storage_ok else "unavailable",
            detail=storage_detail,
        ),
        ComponentReadiness(
            name="llm_provider",
            status=llm_status,
            detail=llm_detail,
        ),
        ComponentReadiness(
            name="ocr_provider",
            status=ocr_status,
            detail=ocr_detail,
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
                "Cloud execution disabled by policy (local execution only; $0.00 spend)."
                if not settings.AWS_EXECUTION_ENABLED
                else "Cloud execution policy active."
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
        phase="local-institutional",
        capabilities=[
            CapabilityItem(
                id="platform_foundation",
                label="API Foundation & Configuration",
                status="implemented",
                phase="core",
                description="FastAPI REST services, typed settings, request tracing, CORS, and provider contracts.",
            ),
            CapabilityItem(
                id="database_schema",
                label="PostgreSQL Persistence & Safeguards",
                status="implemented",
                phase="core",
                description="Normalized SQLAlchemy models, Alembic migrations, restricted roles, and usage ledger.",
            ),
            CapabilityItem(
                id="case_management",
                label="Investigation & Document Management",
                status="implemented",
                phase="core",
                description="Case CRUD, batch ingestion, SHA-256 deduplication, versioning, and local evidence storage.",
            ),
            CapabilityItem(
                id="multilingual_ocr",
                label="Multilingual OCR Pipeline",
                status="implemented" if settings.OCR_PROVIDER == "tesseract" else "mock",
                phase="intelligence",
                description="Local Tesseract OCR supporting English, Tamil, Kannada, Marathi, Telugu, and Bengali.",
            ),
            CapabilityItem(
                id="document_intelligence",
                label="Document Intelligence & Hybrid Extraction",
                status="implemented",
                phase="intelligence",
                description="Classification, canonical field extraction, deterministic span verification, and optional local model assistance.",
            ),
            CapabilityItem(
                id="entity_graph",
                label="Entity Resolution & Knowledge Graph",
                status="implemented",
                phase="intelligence",
                description="Cross-document entity resolution, relationship discovery, and interactive NetworkX/Cytoscape graph.",
            ),
            CapabilityItem(
                id="discrepancy_temporal",
                label="Discrepancy & Timeline Analysis",
                status="implemented",
                phase="intelligence",
                description="Precision-safe D01–D12 discrepancy rules, interval-aware temporal ordering, and As-of Date views.",
            ),
            CapabilityItem(
                id="brahma_orchestration",
                label="BRAHMA Investigation Engine",
                status="implemented",
                phase="orchestration",
                description="12-stage compiled LangGraph workflow with checkpoints, conditional routing, and cache reuse.",
            ),
            CapabilityItem(
                id="verification_critic",
                label="Independent Evidence Verification",
                status="implemented",
                phase="verification",
                description="Multi-dimensional V01–V10 verification, counter-evidence search, and bounded self-correction.",
            ),
            CapabilityItem(
                id="investigation_reports",
                label="Investigation Reports",
                status="implemented",
                phase="outputs",
                description="Immutable 14-section case briefs with inline citations, claim lineage, and printable exports.",
            ),
            CapabilityItem(
                id="ground_truth_centre",
                label="Ground Truth & Validation Centre",
                status="implemented",
                phase="evaluation",
                description="Blind manual annotation, optional assisted provenance tracking, quality audit, and immutable releases.",
            ),
            CapabilityItem(
                id="evaluation_centre",
                label="Evaluation Centre",
                status="implemented",
                phase="evaluation",
                description="CER/WER, classification, extraction, entity, discrepancy, temporal, IoU, and report metrics engine.",
            ),
            CapabilityItem(
                id="experiments_benchmarks",
                label="Experiments & Benchmarks",
                status="implemented",
                phase="evaluation",
                description="Comparative benchmarking (M1–M8), multi-agent ablation (A1–A8), error taxonomy, and reproducibility tracking.",
            ),
            CapabilityItem(
                id="cloud_services",
                label="Cloud Storage & Inference (Optional)",
                status="planned",
                phase="optional",
                description="AWS execution remains disabled by policy in local operation.",
            ),
            CapabilityItem(
                id="news_geospatial",
                label="News & Geospatial Intelligence",
                status="deferred",
                phase="future",
                description="Official-source retrieval and CRS-aware spatial overlays.",
            ),
        ],
        notes=[
            "Local operation requires no cloud credentials or external API calls.",
            "Application-recorded expenditure reflects local ledger tracking only, not live cloud billing.",
            "BhoomiSetu AI provides decision support and never determines legal title, fraud, or entitlement.",
        ],
    )

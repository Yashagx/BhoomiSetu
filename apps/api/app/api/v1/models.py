"""Phase 3B FastAPI routes for Model Status, Provider Routing, and Traceable PoC Document Analysis."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from app.api.v1.cases import _handle_service_exc
from app.configuration.dependencies import get_settings
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from adapters.providers.llm.bedrock import BedrockLLMProvider
from adapters.providers.llm.llamacpp import LlamaCppLLMProvider
from adapters.providers.llm.ollama import OllamaLLMProvider
from core.configuration.settings import Settings
from core.contracts.llm_inference import ModelCapabilityRegistry
from core.db.case_service import CaseServiceError
from core.db.model_execution_service import request_cancel_execution, start_model_analysis
from core.db.models.investigation import Document
from core.db.models.model_execution import ModelExecution
from core.db.session import session_scope

models_router = APIRouter(prefix="/api/v1", tags=["models"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db_url(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PostgreSQL database is not configured.",
        )
    return settings.DATABASE_URL


class ModelAnalysisIn(BaseModel):
    ocr_run_id: uuid.UUID | None = None
    provider: str | None = Field(default=None, max_length=32)
    text_source: str = Field(default="raw_ocr", max_length=24)
    force_reprocess: bool = False
    run_sync: bool = False


def _serialize_exec(ex: ModelExecution) -> dict[str, Any]:
    return {
        "id": str(ex.id),
        "investigation_case_id": str(ex.investigation_case_id),
        "document_id": str(ex.document_id),
        "document_version_id": str(ex.document_version_id),
        "ocr_run_id": str(ex.ocr_run_id),
        "source_checksum": ex.source_checksum,
        "text_source": ex.text_source,
        "task_type": ex.task_type,
        "prompt_version": ex.prompt_version,
        "schema_version": ex.schema_version,
        "provider": ex.provider,
        "model_identifier": ex.model_identifier,
        "model_version": ex.model_version,
        "execution_mode": ex.execution_mode,
        "cache_hit": ex.cache_hit,
        "status": ex.status,
        "validation_status": ex.validation_status,
        "evidence_validation_status": ex.evidence_validation_status,
        "structured_output": ex.structured_output,
        "evidence_verification": ex.evidence_verification,
        "input_tokens": ex.input_tokens,
        "output_tokens": ex.output_tokens,
        "retry_count": ex.retry_count,
        "duration_ms": float(ex.duration_ms) if ex.duration_ms is not None else None,
        "estimated_cost_usd": float(ex.estimated_cost_usd) if ex.estimated_cost_usd is not None else None,
        "actual_recorded_cost_usd": float(ex.actual_recorded_cost_usd) if ex.actual_recorded_cost_usd is not None else None,
        "warnings": list(ex.warnings or []),
        "error_code": ex.error_code,
        "error_message": ex.error_message,
        "created_at": ex.created_at.isoformat(),
        "completed_at": ex.completed_at.isoformat() if ex.completed_at else None,
    }


@models_router.get("/models/status", summary="Active LLM provider, local llama.cpp/Ollama, and Bedrock adapter status")
def models_status(settings: Config) -> dict[str, Any]:
    ollama = OllamaLLMProvider(
        base_url=settings.LLM_LOCAL_URL,
        model_id=settings.LLM_LOCAL_MODEL,
        timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        num_ctx=settings.LLM_NUM_CTX,
    ).get_status()
    llamacpp = LlamaCppLLMProvider(
        base_url=settings.LLM_LLAMACPP_URL,
        model_id=settings.LLM_LOCAL_MODEL,
        timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
    ).get_status()
    bedrock = BedrockLLMProvider(settings).get_status()
    return {
        "active_provider": settings.LLM_PROVIDER,
        "cloud_fallback_enabled": settings.LLM_CLOUD_FALLBACK_ENABLED,
        "aws_execution_enabled": settings.AWS_EXECUTION_ENABLED,
        "local_llamacpp": llamacpp,
        "local_ollama": ollama,
        "mock": {"provider_id": "mock", "available": True, "ready": True, "model_id": "mock-deterministic-v1"},
        "bedrock": bedrock,
    }


@models_router.get("/models/providers", summary="Registered LLM providers")
def models_providers(settings: Config) -> list[dict[str, Any]]:
    st = models_status(settings)
    return [
        {"provider_id": "llamacpp", "available": st["local_llamacpp"]["available"], "ready": st["local_llamacpp"]["ready"]},
        {"provider_id": "ollama", "available": st["local_ollama"]["available"], "ready": st["local_ollama"]["ready"]},
        {"provider_id": "mock", "available": True, "ready": True},
        {
            "provider_id": "bedrock",
            "available": False,
            "ready": False,
            "status_label": st["bedrock"]["status_label"],
        },
    ]


@models_router.get("/models/available", summary="Installed local models discovered via llama.cpp / Ollama")
def models_available(settings: Config) -> dict[str, Any]:
    ollama = OllamaLLMProvider(base_url=settings.LLM_LOCAL_URL, model_id=settings.LLM_LOCAL_MODEL)
    llamacpp = LlamaCppLLMProvider(base_url=settings.LLM_LLAMACPP_URL, model_id=settings.LLM_LOCAL_MODEL).get_status()
    return {
        "configured_model": settings.LLM_LOCAL_MODEL,
        "llamacpp_models": llamacpp.get("loaded_models", []),
        "ollama_models": ollama.get_installed_models(),
        "mock_model": "mock-deterministic-v1",
        "bedrock_model": settings.BEDROCK_MODEL_ID or "unconfigured (disabled)",
    }


@models_router.get("/models/capabilities", summary="Declarative model capability registry")
def models_capabilities() -> list[dict[str, Any]]:
    return ModelCapabilityRegistry.list_capabilities()


@models_router.post("/documents/{document_id}/model-analysis", summary="Run Phase 3B PoC document understanding on OCR output")
def trigger_model_analysis(
    document_id: uuid.UUID,
    payload: ModelAnalysisIn,
    request: Request,
    settings: Config,
) -> dict[str, Any]:
    db_url = _require_db_url(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            ex, created = start_model_analysis(
                session,
                db_url=db_url,
                document_id=document_id,
                ocr_run_id=payload.ocr_run_id,
                provider_preference=payload.provider,
                text_source=payload.text_source,
                force_reprocess=payload.force_reprocess,
                run_sync=payload.run_sync,
                settings=settings,
                request_id=req_id,
            )
            data = _serialize_exec(ex)
            data["cache_hit"] = not created and ex.status == "COMPLETED"
            return data
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@models_router.get("/model-executions/{execution_id}", summary="Get model execution result and evidence verification")
def get_model_execution(
    execution_id: uuid.UUID,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> dict[str, Any]:
    db_url = _require_db_url(settings)
    try:
        with session_scope(db_url) as session:
            ex = session.get(ModelExecution, execution_id)
            if ex is None or (case_id and ex.investigation_case_id != case_id):
                raise CaseServiceError("Model execution not found.", status_code=404, error_code="EXECUTION_NOT_FOUND")
            return _serialize_exec(ex)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@models_router.get("/documents/{document_id}/model-executions", summary="List model execution history for a document")
def list_document_model_executions(
    document_id: uuid.UUID,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[dict[str, Any]]:
    db_url = _require_db_url(settings)
    try:
        with session_scope(db_url) as session:
            doc = session.get(Document, document_id)
            if doc is None or (case_id and doc.investigation_case_id != case_id):
                raise CaseServiceError("Document not found.", status_code=404, error_code="DOCUMENT_NOT_FOUND")
            rows = list(
                session.execute(
                    select(ModelExecution)
                    .where(ModelExecution.document_id == doc.id)
                    .order_by(ModelExecution.created_at.desc())
                ).scalars()
            )
            return [_serialize_exec(r) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@models_router.post("/model-executions/{execution_id}/retry", summary="Retry a model execution")
def retry_model_execution(execution_id: uuid.UUID, request: Request, settings: Config) -> dict[str, Any]:
    db_url = _require_db_url(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            prev = session.get(ModelExecution, execution_id)
            if prev is None:
                raise CaseServiceError("Model execution not found.", status_code=404, error_code="EXECUTION_NOT_FOUND")
            ex, _ = start_model_analysis(
                session,
                db_url=db_url,
                document_id=prev.document_id,
                ocr_run_id=prev.ocr_run_id,
                provider_preference=prev.provider,
                text_source=prev.text_source,
                force_reprocess=True,
                run_sync=False,
                settings=settings,
                request_id=req_id,
            )
            return _serialize_exec(ex)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@models_router.post("/model-executions/{execution_id}/cancel", summary="Cancel active model execution")
def cancel_model_execution(execution_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db_url(settings)
    request_cancel_execution(execution_id)
    try:
        with session_scope(db_url) as session:
            ex = session.get(ModelExecution, execution_id)
            if ex is None:
                raise CaseServiceError("Model execution not found.", status_code=404, error_code="EXECUTION_NOT_FOUND")
            if ex.status in {"QUEUED", "PROCESSING"}:
                ex.status = "CANCELLED"
                ex.error_message = "Cancelled by user request."
            return _serialize_exec(ex)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc

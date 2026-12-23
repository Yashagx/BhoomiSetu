"""Phase 3C FastAPI routes for Document Intelligence Agent, field review, case summaries, and JSON export."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from app.api.v1.cases import _handle_service_exc
from app.configuration.dependencies import get_settings
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from core.configuration.settings import Settings
from core.db.case_service import CaseServiceError
from core.db.intelligence_service import (
    export_document_intelligence,
    get_case_intelligence_summary,
    review_intelligence_field,
    run_document_intelligence,
    serialize_field,
    serialize_run,
)
from core.db.models.intelligence import (
    DocumentFieldReview,
    DocumentIntelligenceField,
    DocumentIntelligenceRun,
)
from core.db.models.investigation import Document, InvestigationCase
from core.db.session import session_scope

intelligence_router = APIRouter(prefix="/api/v1", tags=["document-intelligence"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PostgreSQL database is not configured.",
        )
    return settings.DATABASE_URL


class IntelligenceRunIn(BaseModel):
    ocr_run_id: uuid.UUID | None = None
    execution_mode: str = Field(default="hybrid_local_llm", max_length=32)
    force_reprocess: bool = False
    hide_manifest_labels: bool = True


class CaseIntelligenceIn(BaseModel):
    execution_mode: str = Field(default="deterministic_only", max_length=32)
    force_reprocess: bool = False


class FieldReviewIn(BaseModel):
    action: str = Field(min_length=1, max_length=24)
    expected_revision: int = Field(ge=1)
    new_value: str | None = Field(default=None, max_length=1000)
    reason: str | None = Field(default=None, max_length=1000)
    reviewer: str = Field(default="local_investigator", max_length=128)


@intelligence_router.post("/documents/{document_id}/intelligence", summary="Run Document Intelligence Agent on a document")
def trigger_doc_intelligence(
    document_id: uuid.UUID,
    payload: IntelligenceRunIn,
    request: Request,
    settings: Config,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            run, fields, hit = run_document_intelligence(
                session,
                document_id=document_id,
                settings=settings,
                ocr_run_id=payload.ocr_run_id,
                execution_mode=payload.execution_mode,
                force_reprocess=payload.force_reprocess,
                hide_manifest_labels=payload.hide_manifest_labels,
                request_id=req_id,
            )
            data = serialize_run(run, include_fields=True, fields=fields)
            data["cache_hit"] = hit
            return data
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@intelligence_router.get("/documents/{document_id}/intelligence", summary="Get latest Document Intelligence result")
def get_latest_doc_intelligence(
    document_id: uuid.UUID,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            doc = session.get(Document, document_id)
            if doc is None or (case_id is not None and doc.investigation_case_id != case_id):
                raise CaseServiceError("Document not found.", status_code=404, error_code="DOCUMENT_NOT_FOUND")
            run = session.execute(
                select(DocumentIntelligenceRun)
                .where(DocumentIntelligenceRun.document_id == doc.id)
                .order_by(DocumentIntelligenceRun.created_at.desc())
                .limit(1)
            ).scalar_one_or_none()
            if run is None:
                raise CaseServiceError("No intelligence run found.", status_code=404, error_code="INTELLIGENCE_RUN_NOT_FOUND")
            fields = list(
                session.execute(
                    select(DocumentIntelligenceField)
                    .where(DocumentIntelligenceField.intelligence_run_id == run.id)
                    .order_by(DocumentIntelligenceField.field_group.asc(), DocumentIntelligenceField.field_name.asc())
                ).scalars()
            )
            return serialize_run(run, include_fields=True, fields=fields)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@intelligence_router.get("/documents/{document_id}/intelligence/history", summary="List intelligence run history for a document")
def list_doc_intelligence_history(
    document_id: uuid.UUID,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            doc = session.get(Document, document_id)
            if doc is None or (case_id is not None and doc.investigation_case_id != case_id):
                raise CaseServiceError("Document not found.", status_code=404, error_code="DOCUMENT_NOT_FOUND")
            runs = list(
                session.execute(
                    select(DocumentIntelligenceRun)
                    .where(DocumentIntelligenceRun.document_id == doc.id)
                    .order_by(DocumentIntelligenceRun.created_at.desc())
                ).scalars()
            )
            return [serialize_run(r) for r in runs]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@intelligence_router.get("/intelligence/runs/{run_id}", summary="Get a specific intelligence run")
def get_intelligence_run(
    run_id: uuid.UUID,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(DocumentIntelligenceRun, run_id)
            if run is None or (case_id is not None and run.investigation_case_id != case_id):
                raise CaseServiceError("Intelligence run not found.", status_code=404, error_code="INTELLIGENCE_RUN_NOT_FOUND")
            fields = list(
                session.execute(
                    select(DocumentIntelligenceField)
                    .where(DocumentIntelligenceField.intelligence_run_id == run.id)
                    .order_by(DocumentIntelligenceField.field_group.asc(), DocumentIntelligenceField.field_name.asc())
                ).scalars()
            )
            return serialize_run(run, include_fields=True, fields=fields)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@intelligence_router.get("/intelligence/runs/{run_id}/fields", summary="List extracted fields for an intelligence run")
def list_run_fields(
    run_id: uuid.UUID,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(DocumentIntelligenceRun, run_id)
            if run is None or (case_id is not None and run.investigation_case_id != case_id):
                raise CaseServiceError("Intelligence run not found.", status_code=404, error_code="INTELLIGENCE_RUN_NOT_FOUND")
            fields = list(
                session.execute(
                    select(DocumentIntelligenceField)
                    .where(DocumentIntelligenceField.intelligence_run_id == run.id)
                    .order_by(DocumentIntelligenceField.field_group.asc(), DocumentIntelligenceField.field_name.asc())
                ).scalars()
            )
            return [serialize_field(f) for f in fields]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@intelligence_router.post("/intelligence/fields/{field_id}/review", summary="Submit human review for an extracted field")
def post_field_review(
    field_id: uuid.UUID,
    payload: FieldReviewIn,
    request: Request,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            field, rev = review_intelligence_field(
                session,
                field_id=field_id,
                case_id=case_id,
                action=payload.action.upper(),
                expected_revision=payload.expected_revision,
                new_value=payload.new_value,
                reason=payload.reason,
                reviewer=payload.reviewer,
                request_id=req_id,
            )
            return {
                "field": serialize_field(field),
                "review": {
                    "id": str(rev.id),
                    "action": rev.action,
                    "previous_status": rev.previous_status,
                    "new_status": rev.new_status,
                    "previous_value": rev.previous_value,
                    "new_value": rev.new_value,
                    "reason": rev.reason,
                    "reviewer": rev.reviewer,
                    "created_at": rev.created_at.isoformat(),
                },
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@intelligence_router.get("/intelligence/fields/{field_id}/evidence", summary="Get field evidence & review revision history")
def get_field_evidence(
    field_id: uuid.UUID,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            field = session.get(DocumentIntelligenceField, field_id)
            if field is None or (case_id is not None and field.investigation_case_id != case_id):
                raise CaseServiceError("Field not found.", status_code=404, error_code="FIELD_NOT_FOUND")
            revs = list(
                session.execute(
                    select(DocumentFieldReview)
                    .where(DocumentFieldReview.field_id == field.id)
                    .order_by(DocumentFieldReview.created_at.asc())
                ).scalars()
            )
            return {
                "field": serialize_field(field),
                "review_history": [
                    {
                        "id": str(r.id),
                        "action": r.action,
                        "previous_status": r.previous_status,
                        "new_status": r.new_status,
                        "previous_value": r.previous_value,
                        "new_value": r.new_value,
                        "reason": r.reason,
                        "reviewer": r.reviewer,
                        "created_at": r.created_at.isoformat(),
                    }
                    for r in revs
                ],
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@intelligence_router.post("/cases/{case_id}/intelligence", summary="Run Document Intelligence sequentially across eligible case documents")
def trigger_case_intelligence(
    case_id: uuid.UUID,
    payload: CaseIntelligenceIn,
    request: Request,
    settings: Config,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            case = session.get(InvestigationCase, case_id)
            if case is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            docs = list(
                session.execute(
                    select(Document).where(
                        Document.investigation_case_id == case_id,
                        Document.archived_at.is_(None),
                    )
                ).scalars()
            )
            outcomes: list[dict[str, Any]] = []
            for d in docs:
                try:
                    run, fields, hit = run_document_intelligence(
                        session,
                        document_id=d.id,
                        settings=settings,
                        execution_mode=payload.execution_mode,
                        force_reprocess=payload.force_reprocess,
                        request_id=req_id,
                    )
                    outcomes.append(
                        {
                            "document_id": str(d.id),
                            "status": run.status,
                            "cache_hit": hit,
                            "predicted_category": run.predicted_category,
                            "field_count": len(fields),
                            "run_id": str(run.id),
                        }
                    )
                except CaseServiceError as exc:
                    outcomes.append({"document_id": str(d.id), "status": "SKIPPED", "error": exc.message})
            return {"investigation_case_id": str(case_id), "processed": len(outcomes), "results": outcomes}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@intelligence_router.get("/cases/{case_id}/intelligence/status", summary="Get case intelligence status summary")
def get_case_intelligence_status(case_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            return get_case_intelligence_summary(session, case_id)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@intelligence_router.get("/cases/{case_id}/intelligence/summary", summary="Get case intelligence overview table")
def get_case_intelligence_overview(case_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    return get_case_intelligence_status(case_id, settings)


@intelligence_router.get("/documents/{document_id}/intelligence/export", summary="Export sanitized structured intelligence JSON")
def export_doc_intelligence(
    document_id: uuid.UUID,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            return export_document_intelligence(session, document_id=document_id, case_id=case_id)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc

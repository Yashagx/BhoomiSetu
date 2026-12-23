"""Phase 3A FastAPI routes for local multilingual OCR execution, status, pages, and human corrections."""

from __future__ import annotations

import uuid
from typing import Annotated

from app.api.v1.cases import _handle_service_exc
from app.configuration.dependencies import get_configured_storage_provider, get_settings
from app.schemas.ocr import (
    OCRCaseBatchIn,
    OCRCorrectionIn,
    OCRCorrectionOut,
    OCRPageDetailOut,
    OCRPageSummaryOut,
    OCRRunDetailOut,
    OCRRunSummaryOut,
    OCRStartIn,
)
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from core.configuration.settings import Settings
from core.contracts.ocr_output import LANGUAGE_LABELS, STATE_LANGUAGE_SUGGESTIONS
from core.db.case_service import CaseServiceError, get_case_or_404
from core.db.models.investigation import Document
from core.db.models.ocr import OCRCorrection, OCRRun, OCRRunPage
from core.db.ocr_service import (
    add_ocr_correction,
    build_tesseract_provider,
    get_case_ocr_status,
    list_document_ocr_runs,
    request_cancel_run,
    start_document_ocr,
)
from core.db.session import session_scope

ocr_router = APIRouter(prefix="/api/v1", tags=["ocr"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db_url(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PostgreSQL database is not configured.",
        )
    return settings.DATABASE_URL


def _to_run_summary(r: OCRRun) -> OCRRunSummaryOut:
    return OCRRunSummaryOut(
        id=r.id,
        investigation_case_id=r.investigation_case_id,
        document_id=r.document_id,
        document_version_id=r.document_version_id,
        source_checksum=r.source_checksum,
        engine_name=r.engine_name,
        engine_version=r.engine_version,
        is_mock=r.is_mock,
        language_configuration=r.language_configuration,
        preprocessing_profile=r.preprocessing_profile,
        status=r.status,
        cache_hit=r.cache_hit,
        page_count=r.page_count,
        confidence_summary=r.confidence_summary or {},
        warnings=list(r.warnings or []),
        error_message=r.error_message,
        duration_ms=float(r.duration_ms) if r.duration_ms is not None else None,
        started_at=r.started_at,
        completed_at=r.completed_at,
        created_at=r.created_at,
    )


def _to_corr_out(c: OCRCorrection) -> OCRCorrectionOut:
    return OCRCorrectionOut(
        id=c.id,
        ocr_run_id=c.ocr_run_id,
        page_number=c.page_number,
        word_identifier=c.word_identifier,
        original_value=c.original_value,
        corrected_value=c.corrected_value,
        region_reference=c.region_reference,
        reason=c.reason,
        actor_type=c.actor_type,
        actor_reference=c.actor_reference,
        created_at=c.created_at,
    )


@ocr_router.get("/ocr/status", summary="Local OCR engine availability and status")
def ocr_status(settings: Config) -> dict:
    provider_cfg = settings.OCR_PROVIDER
    if provider_cfg == "mock":
        return {
            "ocr_enabled": settings.OCR_ENABLED,
            "configured_provider": "mock",
            "available": True,
            "is_mock": True,
            "engine_name": "mock",
            "engine_version": "mock-1.0",
            "default_language": settings.OCR_DEFAULT_LANGUAGE,
            "available_languages": [{"code": "eng", "label": "English"}],
            "missing_required_languages": [],
            "state_language_suggestions": STATE_LANGUAGE_SUGGESTIONS,
            "aws_execution_enabled": settings.AWS_EXECUTION_ENABLED,
        }
    tess = build_tesseract_provider(settings)
    st = tess.get_status()
    return {
        "ocr_enabled": settings.OCR_ENABLED,
        "configured_provider": provider_cfg,
        "default_language": settings.OCR_DEFAULT_LANGUAGE,
        "max_workers": settings.OCR_MAX_WORKERS,
        "max_pages": settings.OCR_MAX_PAGES,
        "timeout_seconds": settings.OCR_TIMEOUT_SECONDS,
        "state_language_suggestions": STATE_LANGUAGE_SUGGESTIONS,
        "aws_execution_enabled": settings.AWS_EXECUTION_ENABLED,
        **st,
    }


@ocr_router.get("/ocr/languages", summary="Installed OCR languages and state presets")
def ocr_languages(settings: Config) -> dict:
    if settings.OCR_PROVIDER == "mock":
        return {
            "provider": "mock",
            "is_mock": True,
            "installed": [{"code": "eng", "label": "English"}],
            "suggestions": STATE_LANGUAGE_SUGGESTIONS,
            "labels": LANGUAGE_LABELS,
        }
    tess = build_tesseract_provider(settings)
    codes = tess.get_available_languages()
    return {
        "provider": "tesseract",
        "is_mock": False,
        "installed": [{"code": c, "label": LANGUAGE_LABELS.get(c, c)} for c in codes],
        "suggestions": STATE_LANGUAGE_SUGGESTIONS,
        "labels": LANGUAGE_LABELS,
    }


@ocr_router.post("/documents/{document_id}/ocr", response_model=OCRRunSummaryOut, summary="Trigger OCR on a document")
def trigger_document_ocr(
    document_id: uuid.UUID,
    payload: OCRStartIn,
    request: Request,
    settings: Config,
) -> OCRRunSummaryOut:
    db_url = _require_db_url(settings)
    storage = get_configured_storage_provider(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            run, _created = start_document_ocr(
                session,
                db_url=db_url,
                document_id=document_id,
                version_id=payload.version_id,
                languages=payload.languages,
                preprocessing_profile=payload.preprocessing_profile,
                force_reprocess=payload.force_reprocess,
                settings=settings,
                storage=storage,
                run_sync=payload.run_sync,
                request_id=req_id,
            )
            return _to_run_summary(run)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@ocr_router.get("/documents/{document_id}/ocr/runs", response_model=list[OCRRunSummaryOut], summary="List OCR runs for a document")
def get_document_ocr_runs(
    document_id: uuid.UUID,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[OCRRunSummaryOut]:
    db_url = _require_db_url(settings)
    try:
        with session_scope(db_url) as session:
            doc = session.get(Document, document_id)
            if doc is None or (case_id and doc.investigation_case_id != case_id):
                raise CaseServiceError("Document not found.", status_code=404, error_code="DOCUMENT_NOT_FOUND")
            runs = list_document_ocr_runs(session, document_id, case_id=case_id)
            return [_to_run_summary(r) for r in runs]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@ocr_router.get("/ocr/runs/{run_id}", response_model=OCRRunDetailOut, summary="Get OCR run details and corrections")
def get_ocr_run(
    run_id: uuid.UUID,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> OCRRunDetailOut:
    db_url = _require_db_url(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(OCRRun, run_id)
            if run is None or (case_id and run.investigation_case_id != case_id):
                raise CaseServiceError("OCR run not found.", status_code=404, error_code="OCR_RUN_NOT_FOUND")
            corrs = list(
                session.execute(
                    select(OCRCorrection)
                    .where(OCRCorrection.ocr_run_id == run.id)
                    .order_by(OCRCorrection.created_at.desc())
                ).scalars()
            )
            base = _to_run_summary(run)
            return OCRRunDetailOut(
                **base.model_dump(),
                raw_text=run.raw_text,
                normalized_text=run.normalized_text,
                configuration_fingerprint=run.configuration_fingerprint,
                corrections=[_to_corr_out(c) for c in corrs],
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@ocr_router.get("/ocr/runs/{run_id}/pages", response_model=list[OCRPageSummaryOut], summary="List pages for an OCR run")
def get_ocr_run_pages(
    run_id: uuid.UUID,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[OCRPageSummaryOut]:
    db_url = _require_db_url(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(OCRRun, run_id)
            if run is None or (case_id and run.investigation_case_id != case_id):
                raise CaseServiceError("OCR run not found.", status_code=404, error_code="OCR_RUN_NOT_FOUND")
            pages = list(
                session.execute(
                    select(OCRRunPage).where(OCRRunPage.ocr_run_id == run.id).order_by(OCRRunPage.page_number.asc())
                ).scalars()
            )
            return [
                OCRPageSummaryOut(
                    id=p.id,
                    ocr_run_id=p.ocr_run_id,
                    page_number=p.page_number,
                    original_width=p.original_width,
                    original_height=p.original_height,
                    processed_width=p.processed_width,
                    processed_height=p.processed_height,
                    extraction_method=p.extraction_method,
                    language_hints=list(p.language_hints or []),
                    raw_text=p.raw_text,
                    normalized_text=p.normalized_text,
                    confidence_summary=p.confidence_summary or {},
                    word_count=p.word_count,
                    transformation_metadata=p.transformation_metadata or {},
                    warnings=list(p.warnings or []),
                    processing_duration_ms=float(p.processing_duration_ms) if p.processing_duration_ms is not None else None,
                )
                for p in pages
            ]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@ocr_router.get("/ocr/runs/{run_id}/pages/{page_number}", response_model=OCRPageDetailOut, summary="Get page text, word boxes, and corrections")
def get_ocr_run_page(
    run_id: uuid.UUID,
    page_number: int,
    settings: Config,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
) -> OCRPageDetailOut:
    db_url = _require_db_url(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(OCRRun, run_id)
            if run is None or (case_id and run.investigation_case_id != case_id):
                raise CaseServiceError("OCR run not found.", status_code=404, error_code="OCR_RUN_NOT_FOUND")
            p = session.execute(
                select(OCRRunPage).where(OCRRunPage.ocr_run_id == run.id, OCRRunPage.page_number == page_number)
            ).scalar_one_or_none()
            if p is None:
                raise CaseServiceError("OCR page not found.", status_code=404, error_code="PAGE_NOT_FOUND")
            corrs = list(
                session.execute(
                    select(OCRCorrection)
                    .where(OCRCorrection.ocr_run_id == run.id, OCRCorrection.page_number == page_number)
                    .order_by(OCRCorrection.created_at.desc())
                ).scalars()
            )
            return OCRPageDetailOut(
                id=p.id,
                ocr_run_id=p.ocr_run_id,
                page_number=p.page_number,
                original_width=p.original_width,
                original_height=p.original_height,
                processed_width=p.processed_width,
                processed_height=p.processed_height,
                extraction_method=p.extraction_method,
                language_hints=list(p.language_hints or []),
                raw_text=p.raw_text,
                normalized_text=p.normalized_text,
                confidence_summary=p.confidence_summary or {},
                word_count=p.word_count,
                transformation_metadata=p.transformation_metadata or {},
                warnings=list(p.warnings or []),
                processing_duration_ms=float(p.processing_duration_ms) if p.processing_duration_ms is not None else None,
                words=list(p.words or []),
                corrections=[_to_corr_out(c) for c in corrs],
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@ocr_router.post("/ocr/runs/{run_id}/retry", response_model=OCRRunSummaryOut, summary="Retry OCR run with same configuration")
def retry_ocr_run(run_id: uuid.UUID, request: Request, settings: Config) -> OCRRunSummaryOut:
    db_url = _require_db_url(settings)
    storage = get_configured_storage_provider(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            prev = session.get(OCRRun, run_id)
            if prev is None:
                raise CaseServiceError("OCR run not found.", status_code=404, error_code="OCR_RUN_NOT_FOUND")
            new_run, _ = start_document_ocr(
                session,
                db_url=db_url,
                document_id=prev.document_id,
                version_id=prev.document_version_id,
                languages=prev.language_configuration,
                preprocessing_profile=prev.preprocessing_profile,
                force_reprocess=True,
                settings=settings,
                storage=storage,
                request_id=req_id,
            )
            return _to_run_summary(new_run)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@ocr_router.post("/ocr/runs/{run_id}/cancel", response_model=OCRRunSummaryOut, summary="Request cancellation of active OCR run")
def cancel_ocr_run(run_id: uuid.UUID, settings: Config) -> OCRRunSummaryOut:
    db_url = _require_db_url(settings)
    try:
        request_cancel_run(run_id)
        with session_scope(db_url) as session:
            run = session.get(OCRRun, run_id)
            if run is None:
                raise CaseServiceError("OCR run not found.", status_code=404, error_code="OCR_RUN_NOT_FOUND")
            if run.status in {"QUEUED", "PROCESSING"}:
                run.status = "CANCELLED"
                run.error_message = "Cancelled by user request."
            return _to_run_summary(run)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@ocr_router.post("/ocr/runs/{run_id}/corrections", response_model=OCRCorrectionOut, status_code=201, summary="Save human OCR correction separately")
def post_ocr_correction(
    run_id: uuid.UUID,
    payload: OCRCorrectionIn,
    request: Request,
    settings: Config,
) -> OCRCorrectionOut:
    db_url = _require_db_url(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            corr = add_ocr_correction(
                session,
                run_id=run_id,
                page_number=payload.page_number,
                word_identifier=payload.word_identifier,
                corrected_value=payload.corrected_value,
                reason=payload.reason,
                request_id=req_id,
            )
            return _to_corr_out(corr)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@ocr_router.post("/cases/{case_id}/ocr", summary="Batch process all eligible documents in a case")
def batch_case_ocr(
    case_id: uuid.UUID,
    payload: OCRCaseBatchIn,
    request: Request,
    settings: Config,
) -> dict:
    db_url = _require_db_url(settings)
    storage = get_configured_storage_provider(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            case = get_case_or_404(session, case_id)
            docs = list(
                session.execute(
                    select(Document).where(Document.investigation_case_id == case.id, Document.archived_at.is_(None))
                ).scalars()
            )
            started: list[dict] = []
            skipped: list[dict] = []
            failed: list[dict] = []
            for d in docs:
                try:
                    run, created = start_document_ocr(
                        session,
                        db_url=db_url,
                        document_id=d.id,
                        version_id=None,
                        languages=payload.languages,
                        preprocessing_profile=payload.preprocessing_profile,
                        force_reprocess=payload.force_reprocess,
                        settings=settings,
                        storage=storage,
                        request_id=req_id,
                    )
                    item = {"document_id": str(d.id), "run_id": str(run.id), "status": run.status, "cached": not created}
                    if not created and run.status == "COMPLETED":
                        skipped.append(item)
                    else:
                        started.append(item)
                except CaseServiceError as exc:
                    failed.append({"document_id": str(d.id), "error": exc.message})
            return {
                "case_id": str(case.id),
                "total_eligible": len(docs),
                "started": len(started),
                "cached_or_active": len(skipped),
                "failed": len(failed),
                "items": started + skipped,
                "errors": failed,
            }
    except (OperationalError, SQLAlchemyError) as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL database is unavailable.") from exc
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@ocr_router.get("/cases/{case_id}/ocr/status", summary="Case-level OCR processing summary")
def case_ocr_status(case_id: uuid.UUID, settings: Config) -> dict:
    db_url = _require_db_url(settings)
    try:
        with session_scope(db_url) as session:
            return get_case_ocr_status(session, case_id)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc

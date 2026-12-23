"""Phase 3A OCR Service: eligibility validation, caching, bounded local job execution, and corrections."""

from __future__ import annotations

import hashlib
import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adapters.providers.ocr.mock import MockOCRProvider
from adapters.providers.ocr.tesseract import OCRProviderError, TesseractOCRProvider
from adapters.providers.storage.base import StorageProvider
from core.configuration.settings import Settings
from core.contracts.ocr_output import (
    STATE_LANGUAGE_SUGGESTIONS,
    compute_config_fingerprint,
    normalize_ocr_text,
    summarize_word_confidences,
)
from core.contracts.providers import OCRRequest
from core.db.case_service import CaseServiceError, get_case_or_404, record_audit_event
from core.db.models.investigation import Document, DocumentPage, DocumentVersion, InvestigationCase
from core.db.models.ledger import ProcessingJob
from core.db.models.ocr import OCRCorrection, OCRRun, OCRRunPage
from core.db.session import session_scope

logger = logging.getLogger("bhoomisetu.ocr")

SUPPORTED_OCR_MIMES: frozenset[str] = frozenset({"image/png", "image/jpeg", "application/pdf"})
SUPPORTED_PREPROCESSING_PROFILES: frozenset[str] = frozenset({"minimal", "standard", "scanned_enhanced"})

_EXECUTOR_LOCK = threading.Lock()
_EXECUTOR: ThreadPoolExecutor | None = None
_CANCEL_FLAGS: set[uuid.UUID] = set()
_CANCEL_LOCK = threading.Lock()


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _get_executor(max_workers: int = 2) -> ThreadPoolExecutor:
    global _EXECUTOR
    with _EXECUTOR_LOCK:
        if _EXECUTOR is None:
            _EXECUTOR = ThreadPoolExecutor(max_workers=max(1, min(max_workers, 4)), thread_name_prefix="bs-ocr")
        return _EXECUTOR


def request_cancel_run(run_id: uuid.UUID) -> None:
    with _CANCEL_LOCK:
        _CANCEL_FLAGS.add(run_id)


def _is_cancelled(run_id: uuid.UUID) -> bool:
    with _CANCEL_LOCK:
        return run_id in _CANCEL_FLAGS


def _clear_cancel(run_id: uuid.UUID) -> None:
    with _CANCEL_LOCK:
        _CANCEL_FLAGS.discard(run_id)


def build_tesseract_provider(settings: Settings) -> TesseractOCRProvider:
    tessdata = settings.TESSDATA_PREFIX
    if not tessdata:
        import os
        from pathlib import Path

        d_td = Path(os.environ.get("BHOOMISETU_HOME", r"D:\BhoomiSetu")) / "Runtime" / "Tesseract" / "tessdata"
        local_td = Path(os.environ.get("LOCALAPPDATA", "")) / "BhoomiSetu" / "tesseract" / "tessdata"
        if d_td.is_dir():
            tessdata = str(d_td)
        elif local_td.is_dir():
            tessdata = str(local_td)
    return TesseractOCRProvider(
        tesseract_cmd=settings.TESSERACT_CMD,
        tessdata_dir=tessdata,
        timeout_seconds=settings.OCR_TIMEOUT_SECONDS,
        pdf_dpi=settings.OCR_PDF_DPI,
        confidence_high=settings.OCR_CONFIDENCE_HIGH,
        confidence_medium=settings.OCR_CONFIDENCE_MEDIUM,
    )


def get_recommended_language(state: str | None, default_lang: str = "eng") -> str:
    if state and state in STATE_LANGUAGE_SUGGESTIONS:
        return STATE_LANGUAGE_SUGGESTIONS[state]
    return default_lang


def _validate_eligibility(
    session: Session,
    *,
    document_id: uuid.UUID,
    version_id: uuid.UUID | None,
    storage: StorageProvider,
    settings: Settings,
) -> tuple[InvestigationCase, Document, DocumentVersion, bytes]:
    doc = session.get(Document, document_id)
    if doc is None:
        raise CaseServiceError("Document not found.", status_code=404, error_code="DOCUMENT_NOT_FOUND")
    if doc.archived_at is not None:
        raise CaseServiceError("Archived documents are not eligible for OCR.", status_code=409, error_code="DOCUMENT_ARCHIVED")

    case = get_case_or_404(session, doc.investigation_case_id)
    if case.status == "ARCHIVED":
        raise CaseServiceError("Archived investigations are not eligible for OCR.", status_code=409, error_code="CASE_ARCHIVED")

    if version_id is not None:
        ver = session.execute(
            select(DocumentVersion).where(
                DocumentVersion.id == version_id,
                DocumentVersion.document_id == doc.id,
                DocumentVersion.investigation_case_id == case.id,
            )
        ).scalar_one_or_none()
    else:
        ver = session.execute(
            select(DocumentVersion).where(
                DocumentVersion.document_id == doc.id,
                DocumentVersion.investigation_case_id == case.id,
                DocumentVersion.version_number == doc.current_version_number,
            )
        ).scalar_one_or_none()

    if ver is None:
        raise CaseServiceError("Requested document version not found in this investigation.", status_code=404, error_code="VERSION_NOT_FOUND")
    if ver.mime_type not in SUPPORTED_OCR_MIMES:
        raise CaseServiceError(f"Unsupported MIME type for OCR: {ver.mime_type}", status_code=422, error_code="UNSUPPORTED_MIME")
    if ver.page_count > settings.OCR_MAX_PAGES:
        raise CaseServiceError(
            f"Document page count ({ver.page_count}) exceeds OCR_MAX_PAGES ({settings.OCR_MAX_PAGES}).",
            status_code=422,
            error_code="OCR_PAGE_LIMIT",
        )
    if ver.integrity_status == "CORRUPTED":
        raise CaseServiceError("Document integrity status is CORRUPTED; OCR blocked.", status_code=409, error_code="INTEGRITY_FAILED")

    try:
        raw_bytes = storage.get_bytes(ver.storage_key)
    except FileNotFoundError as exc:
        raise CaseServiceError("Stored document bytes are missing.", status_code=409, error_code="STORAGE_MISSING") from exc

    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    if actual_sha != ver.checksum_sha256:
        raise CaseServiceError(
            "Stored document SHA-256 checksum mismatch; refusing to process tampered evidence.",
            status_code=409,
            error_code="CHECKSUM_MISMATCH",
        )
    return case, doc, ver, raw_bytes


def recover_stale_ocr_jobs(session: Session) -> int:
    """Mark interrupted QUEUED/PROCESSING runs from prior process lifetimes as FAILED (never COMPLETED)."""
    stale_runs = list(
        session.execute(select(OCRRun).where(OCRRun.status.in_(("QUEUED", "PROCESSING")))).scalars()
    )
    count = 0
    for run in stale_runs:
        run.status = "FAILED"
        run.error_message = "Job interrupted by server restart before completion."
        run.completed_at = _utcnow()
        if run.processing_job_id:
            job = session.get(ProcessingJob, run.processing_job_id)
            if job and job.status in ("queued", "processing"):
                job.status = "failed"
                job.error_code = "INTERRUPTED"
                job.completed_at = _utcnow()
        count += 1
    if count:
        session.flush()
    return count


def _execute_ocr_run_sync(
    *,
    run_id: uuid.UUID,
    db_url: str,
    raw_bytes: bytes,
    mime_type: str,
    lang_spec: str,
    preprocessing_profile: str,
    settings: Settings,
    use_mock: bool,
) -> None:
    t_start = time.perf_counter()
    started_at = _utcnow()
    try:
        with session_scope(db_url) as s:
            run = s.get(OCRRun, run_id)
            if run is None:
                return
            if _is_cancelled(run_id) or run.status == "CANCELLED":
                run.status = "CANCELLED"
                run.completed_at = _utcnow()
                if run.processing_job_id:
                    job = s.get(ProcessingJob, run.processing_job_id)
                    if job:
                        job.status = "cancelled"
                        job.completed_at = _utcnow()
                return
            run.status = "PROCESSING"
            run.started_at = started_at
            if run.processing_job_id:
                job = s.get(ProcessingJob, run.processing_job_id)
                if job:
                    job.status = "processing"
                    job.started_at = started_at

        if use_mock:
            mock = MockOCRProvider()
            resp = mock.extract(
                OCRRequest(
                    document_id=str(run_id),
                    source_reference=f"sha256:{hashlib.sha256(raw_bytes).hexdigest()}",
                    language_hints=lang_spec.split("+"),
                    max_pages=settings.OCR_MAX_PAGES,
                )
            )
            page_outputs = []
            for p in resp.pages:
                from core.contracts.ocr_output import OCRPageOutput

                page_outputs.append(
                    OCRPageOutput(
                        page_number=p.page_number,
                        raw_text=p.text,
                        normalized_text=normalize_ocr_text(p.text),
                        extraction_method="mock_ocr",
                        language_hints=lang_spec.split("+"),
                        confidence_summary={
                            "average_confidence": None,
                            "valid_word_count": 0,
                            "total_word_count": len(p.text.split()),
                            "high_confidence_count": 0,
                            "medium_confidence_count": 0,
                            "low_confidence_count": 0,
                            "low_confidence_ratio": 0.0,
                            "note": "Mock OCR output only.",
                        },
                        word_count=len(p.text.split()),
                        words=[],
                        processing_duration_ms=resp.duration_ms,
                        warnings=p.warnings,
                    )
                )
        else:
            provider = build_tesseract_provider(settings)
            page_outputs = provider.extract_document_bytes(
                raw_bytes,
                mime_type=mime_type,
                lang_spec=lang_spec,
                preprocessing_profile=preprocessing_profile,
                max_pages=settings.OCR_MAX_PAGES,
            )

        if _is_cancelled(run_id):
            with session_scope(db_url) as s:
                run = s.get(OCRRun, run_id)
                if run:
                    run.status = "CANCELLED"
                    run.completed_at = _utcnow()
                    run.duration_ms = Decimal(str(round((time.perf_counter() - t_start) * 1000, 3)))
                    if run.processing_job_id:
                        job = s.get(ProcessingJob, run.processing_job_id)
                        if job:
                            job.status = "cancelled"
                            job.completed_at = _utcnow()
            return

        all_words: list[dict[str, Any]] = []
        raw_parts: list[str] = []
        norm_parts: list[str] = []
        all_warnings: list[str] = []
        for p in page_outputs:
            raw_parts.append(p.raw_text)
            norm_parts.append(p.normalized_text)
            all_warnings.extend(p.warnings)
            all_words.extend(w.model_dump() for w in p.words)

        doc_summary = summarize_word_confidences(
            all_words,
            high_threshold=settings.OCR_CONFIDENCE_HIGH,
            medium_threshold=settings.OCR_CONFIDENCE_MEDIUM,
        )
        duration_ms = round((time.perf_counter() - t_start) * 1000, 3)

        with session_scope(db_url) as s:
            run = s.get(OCRRun, run_id)
            if run is None:
                return
            for p in page_outputs:
                s.add(
                    OCRRunPage(
                        ocr_run_id=run.id,
                        page_number=p.page_number,
                        original_width=p.original_width,
                        original_height=p.original_height,
                        processed_width=p.processed_width,
                        processed_height=p.processed_height,
                        extraction_method=p.extraction_method,
                        language_hints=p.language_hints,
                        raw_text=p.raw_text,
                        normalized_text=p.normalized_text,
                        confidence_summary=p.confidence_summary,
                        word_count=p.word_count,
                        words=[w.model_dump() for w in p.words],
                        transformation_metadata=p.transformation_metadata,
                        warnings=p.warnings,
                        processing_duration_ms=Decimal(str(round(p.processing_duration_ms, 3))),
                    )
                )
                # Keep document_pages updated safely for latest OCR metadata (never touches evidence_references)
                dp = s.execute(
                    select(DocumentPage).where(
                        DocumentPage.document_version_id == run.document_version_id,
                        DocumentPage.page_number == p.page_number,
                    )
                ).scalar_one_or_none()
                avg_conf = p.confidence_summary.get("average_confidence")
                conf_dec = Decimal(str(round(avg_conf / 100.0, 4))) if avg_conf is not None else None
                if dp is None:
                    s.add(
                        DocumentPage(
                            document_version_id=run.document_version_id,
                            page_number=p.page_number,
                            image_width=p.original_width,
                            image_height=p.original_height,
                            extracted_text=p.raw_text,
                            language=run.language_configuration[:16],
                            ocr_confidence=conf_dec,
                            processing_metadata={"ocr_run_id": str(run.id), "extraction_method": p.extraction_method},
                        )
                    )
                else:
                    dp.extracted_text = p.raw_text
                    dp.language = run.language_configuration[:16]
                    dp.ocr_confidence = conf_dec
                    dp.processing_metadata = {
                        **(dp.processing_metadata or {}),
                        "ocr_run_id": str(run.id),
                        "extraction_method": p.extraction_method,
                    }

            run.status = "COMPLETED"
            run.page_count = len(page_outputs)
            run.raw_text = "\n\n".join(raw_parts)
            run.normalized_text = "\n\n".join(norm_parts)
            run.confidence_summary = doc_summary
            run.warnings = all_warnings[:50]
            run.duration_ms = Decimal(str(duration_ms))
            run.completed_at = _utcnow()

            doc = s.get(Document, run.document_id)
            if doc:
                doc.processing_status = "OCR_COMPLETED" if not use_mock else "MOCK_OCR_COMPLETED"

            if run.processing_job_id:
                job = s.get(ProcessingJob, run.processing_job_id)
                if job:
                    job.status = "completed"
                    job.progress = 100
                    job.current_step = "completed"
                    job.completed_at = _utcnow()

            record_audit_event(
                s,
                case_id=run.investigation_case_id,
                event_type="ocr_completed",
                resource_type="ocr_run",
                resource_id=str(run.id),
                action="ocr_complete",
                metadata={
                    "document_id": str(run.document_id),
                    "engine": run.engine_name,
                    "languages": run.language_configuration,
                    "profile": run.preprocessing_profile,
                    "page_count": run.page_count,
                    "word_count": doc_summary.get("total_word_count", 0),
                    "duration_ms": duration_ms,
                },
            )
    except (OCRProviderError, OSError, ValueError, RuntimeError) as exc:
        logger.warning(f"OCR run {run_id} failed: {exc}")
        with session_scope(db_url) as s:
            run = s.get(OCRRun, run_id)
            if run:
                run.status = "FAILED"
                run.error_message = str(exc)[:1000]
                run.duration_ms = Decimal(str(round((time.perf_counter() - t_start) * 1000, 3)))
                run.completed_at = _utcnow()
                if run.processing_job_id:
                    job = s.get(ProcessingJob, run.processing_job_id)
                    if job:
                        job.status = "failed"
                        job.error_code = exc.__class__.__name__[:64]
                        job.completed_at = _utcnow()
    finally:
        _clear_cancel(run_id)


def start_document_ocr(
    session: Session,
    *,
    db_url: str,
    document_id: uuid.UUID,
    version_id: uuid.UUID | None,
    languages: str | None,
    preprocessing_profile: str,
    force_reprocess: bool,
    settings: Settings,
    storage: StorageProvider,
    run_sync: bool = False,
    request_id: str | None = None,
) -> tuple[OCRRun, bool]:
    """
    Validate eligibility, check deterministic case-scoped cache, prevent duplicate active runs,
    and schedule (or run synchronously) local OCR execution.
    Returns (ocr_run, created_new).
    """
    if not settings.OCR_ENABLED:
        raise CaseServiceError("Local OCR is disabled via OCR_ENABLED=false.", status_code=503, error_code="OCR_DISABLED")
    if preprocessing_profile not in SUPPORTED_PREPROCESSING_PROFILES:
        raise CaseServiceError(
            f"Unsupported preprocessing_profile '{preprocessing_profile}'. Allowed: minimal, standard, scanned_enhanced.",
            status_code=422,
            error_code="INVALID_PROFILE",
        )

    case, doc, ver, raw_bytes = _validate_eligibility(
        session,
        document_id=document_id,
        version_id=version_id,
        storage=storage,
        settings=settings,
    )

    use_mock = settings.OCR_PROVIDER == "mock"
    if settings.OCR_PROVIDER == "textract":
        raise CaseServiceError("Amazon Textract is disabled (AWS_EXECUTION_ENABLED=false).", status_code=503, error_code="AWS_DISABLED")

    lang_spec = (languages or doc.primary_language or get_recommended_language(case.state, settings.OCR_DEFAULT_LANGUAGE)).strip()
    if use_mock:
        engine_name = "mock"
        engine_version = "mock-1.0"
        lang_fp = "mock"
    else:
        provider = build_tesseract_provider(settings)
        if not provider.is_available():
            raise CaseServiceError(
                "Tesseract OCR is not installed or unavailable on this machine. Do not fall back silently to mock OCR.",
                status_code=503,
                error_code="OCR_ENGINE_UNAVAILABLE",
            )
        try:
            validated_langs = provider.validate_languages(lang_spec)
        except OCRProviderError as exc:
            raise CaseServiceError(str(exc), status_code=422, error_code="OCR_LANGUAGE_MISSING") from exc
        lang_spec = "+".join(validated_langs)
        engine_name = "tesseract"
        engine_version = provider.get_version()
        lang_fp = provider.language_data_fingerprint(lang_spec)

    cfg_fp = compute_config_fingerprint(
        source_checksum=ver.checksum_sha256,
        document_version_id=str(ver.id),
        engine_name=engine_name,
        engine_version=engine_version,
        language_configuration=lang_spec,
        language_data_fingerprint=lang_fp,
        preprocessing_profile=preprocessing_profile,
        pdf_dpi=settings.OCR_PDF_DPI,
    )

    # Prevent duplicate active execution for identical document version & config
    active_run = session.execute(
        select(OCRRun).where(
            OCRRun.investigation_case_id == case.id,
            OCRRun.document_version_id == ver.id,
            OCRRun.configuration_fingerprint == cfg_fp,
            OCRRun.status.in_(("QUEUED", "PROCESSING")),
        )
    ).scalar_one_or_none()
    if active_run is not None:
        return active_run, False

    # Case-scoped deterministic cache check
    if not force_reprocess:
        cached = session.execute(
            select(OCRRun)
            .where(
                OCRRun.investigation_case_id == case.id,
                OCRRun.document_version_id == ver.id,
                OCRRun.configuration_fingerprint == cfg_fp,
                OCRRun.status == "COMPLETED",
            )
            .order_by(OCRRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if cached is not None:
            return cached, False

    job = ProcessingJob(
        investigation_case_id=case.id,
        job_type="ocr_document",
        status="queued",
        current_step="queued",
        progress=0,
        idempotency_key=f"ocr-{ver.id}-{uuid.uuid4().hex[:12]}",
        metadata_json={"document_id": str(doc.id), "engine": engine_name, "languages": lang_spec, "profile": preprocessing_profile},
    )
    session.add(job)
    session.flush()

    run = OCRRun(
        investigation_case_id=case.id,
        document_id=doc.id,
        document_version_id=ver.id,
        processing_job_id=job.id,
        source_checksum=ver.checksum_sha256,
        engine_name=engine_name,
        engine_version=engine_version,
        is_mock=use_mock,
        language_configuration=lang_spec,
        language_data_fingerprint=lang_fp,
        preprocessing_profile=preprocessing_profile,
        configuration_fingerprint=cfg_fp,
        cache_hit=False,
        status="QUEUED",
    )
    session.add(run)
    session.flush()

    record_audit_event(
        session,
        case_id=case.id,
        event_type="ocr_started",
        resource_type="ocr_run",
        resource_id=str(run.id),
        action="ocr_start",
        request_id=request_id,
        metadata={
            "document_id": str(doc.id),
            "version_id": str(ver.id),
            "engine": engine_name,
            "languages": lang_spec,
            "profile": preprocessing_profile,
            "force_reprocess": force_reprocess,
        },
    )
    run_id = run.id
    mime_type = ver.mime_type
    session.commit()

    if run_sync:
        _execute_ocr_run_sync(
            run_id=run_id,
            db_url=db_url,
            raw_bytes=raw_bytes,
            mime_type=mime_type,
            lang_spec=lang_spec,
            preprocessing_profile=preprocessing_profile,
            settings=settings,
            use_mock=use_mock,
        )
        session.expire_all()
        refreshed = session.get(OCRRun, run_id)
        return refreshed or run, True

    _get_executor(settings.OCR_MAX_WORKERS).submit(
        _execute_ocr_run_sync,
        run_id=run_id,
        db_url=db_url,
        raw_bytes=raw_bytes,
        mime_type=mime_type,
        lang_spec=lang_spec,
        preprocessing_profile=preprocessing_profile,
        settings=settings,
        use_mock=use_mock,
    )
    return run, True


def add_ocr_correction(
    session: Session,
    *,
    run_id: uuid.UUID,
    page_number: int,
    word_identifier: str | None,
    corrected_value: str,
    reason: str | None = None,
    request_id: str | None = None,
) -> OCRCorrection:
    """Record human OCR correction separately — NEVER overwrites raw engine output."""
    run = session.get(OCRRun, run_id)
    if run is None:
        raise CaseServiceError("OCR run not found.", status_code=404, error_code="OCR_RUN_NOT_FOUND")
    clean = corrected_value.strip()
    if not clean:
        raise CaseServiceError("Corrected value cannot be empty.", status_code=422, error_code="EMPTY_CORRECTION")

    page = session.execute(
        select(OCRRunPage).where(OCRRunPage.ocr_run_id == run.id, OCRRunPage.page_number == page_number)
    ).scalar_one_or_none()
    if page is None:
        raise CaseServiceError(f"Page {page_number} not found in this OCR run.", status_code=404, error_code="PAGE_NOT_FOUND")

    orig_val: str | None = None
    region_ref: dict[str, Any] | None = None
    if word_identifier:
        match = next((w for w in (page.words or []) if w.get("word_identifier") == word_identifier), None)
        if match is None:
            raise CaseServiceError("Word identifier not found on this page.", status_code=404, error_code="WORD_NOT_FOUND")
        orig_val = match.get("text")
        region_ref = match.get("normalized_bounding_box")

    corr = OCRCorrection(
        ocr_run_id=run.id,
        investigation_case_id=run.investigation_case_id,
        page_number=page_number,
        word_identifier=word_identifier,
        original_value=orig_val,
        corrected_value=clean,
        region_reference=region_ref,
        reason=reason.strip() if reason else None,
        actor_type="local_development_user",
        actor_reference="local_dev_investigator",
    )
    session.add(corr)
    session.flush()
    record_audit_event(
        session,
        case_id=run.investigation_case_id,
        event_type="ocr_correction_added",
        resource_type="ocr_correction",
        resource_id=str(corr.id),
        action="ocr_correction",
        request_id=request_id,
        metadata={"ocr_run_id": str(run.id), "page_number": page_number, "word_identifier": word_identifier},
    )
    session.flush()
    return corr


def get_case_ocr_status(session: Session, case_id: uuid.UUID) -> dict[str, Any]:
    case = get_case_or_404(session, case_id)
    docs = list(
        session.execute(
            select(Document).where(Document.investigation_case_id == case.id, Document.archived_at.is_(None))
        ).scalars()
    )
    completed = 0
    processing = 0
    failed = 0
    skipped = 0
    doc_statuses: list[dict[str, Any]] = []
    for d in docs:
        latest_run = session.execute(
            select(OCRRun)
            .where(OCRRun.document_id == d.id, OCRRun.investigation_case_id == case.id)
            .order_by(OCRRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if latest_run is None:
            st = "NOT_PROCESSED"
        else:
            st = latest_run.status
            if st == "COMPLETED":
                completed += 1
            elif st in {"QUEUED", "PROCESSING"}:
                processing += 1
            elif st in {"FAILED", "CANCELLED"}:
                failed += 1
        doc_statuses.append(
            {
                "document_id": str(d.id),
                "filename": d.original_filename,
                "status": st,
                "latest_run_id": str(latest_run.id) if latest_run else None,
                "languages": latest_run.language_configuration if latest_run else None,
                "average_confidence": (latest_run.confidence_summary or {}).get("average_confidence") if latest_run else None,
                "completed_at": latest_run.completed_at.isoformat() if latest_run and latest_run.completed_at else None,
            }
        )
    return {
        "case_id": str(case.id),
        "recommended_languages": get_recommended_language(case.state),
        "total_eligible": len(docs),
        "completed": completed,
        "processing": processing,
        "failed": failed,
        "skipped": skipped,
        "documents": doc_statuses,
    }


def list_document_ocr_runs(session: Session, document_id: uuid.UUID, case_id: uuid.UUID | None = None) -> list[OCRRun]:
    stmt = select(OCRRun).where(OCRRun.document_id == document_id)
    if case_id:
        stmt = stmt.where(OCRRun.investigation_case_id == case_id)
    return list(session.execute(stmt.order_by(OCRRun.created_at.desc())).scalars())


def count_ocr_corrections(session: Session, run_id: uuid.UUID) -> int:
    return session.execute(select(func.count(OCRCorrection.id)).where(OCRCorrection.ocr_run_id == run_id)).scalar_one()

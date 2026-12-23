"""Phase 3C Document Intelligence persistence, caching, case batch execution, and human review service."""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agents.document.agent import DocumentIntelligenceAgent
from core.configuration.settings import Settings
from core.contracts.document_intelligence import (
    AGENT_VERSION_3C,
    EXTRACTION_RULE_VERSION_3C,
    INTELLIGENCE_SCHEMA_VERSION_3C,
    DocumentIntelligenceInput,
    compute_intelligence_cache_key,
    sanitize_intelligence_export,
)
from core.contracts.llm_inference import PROMPT_VERSION_POC
from core.db.case_service import CaseServiceError, record_audit_event
from core.db.models.intelligence import (
    DocumentFieldReview,
    DocumentIntelligenceField,
    DocumentIntelligenceRun,
)
from core.db.models.investigation import Document
from core.db.models.ledger import ProcessingJob
from core.db.models.ocr import OCRCorrection, OCRRun, OCRRunPage
from core.model_router.router import get_llm_provider


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _load_ocr_pages(session: Session, ocr_run: OCRRun) -> tuple[list[dict[str, Any]], str]:
    pages = list(
        session.execute(
            select(OCRRunPage).where(OCRRunPage.ocr_run_id == ocr_run.id).order_by(OCRRunPage.page_number.asc())
        ).scalars()
    )
    corr_count = session.execute(
        select(func.count(OCRCorrection.id)).where(OCRCorrection.ocr_run_id == ocr_run.id)
    ).scalar_one()
    page_dicts: list[dict[str, Any]] = []
    for p in pages:
        page_dicts.append(
            {
                "page_number": p.page_number,
                "raw_text": p.raw_text or "",
                "text": p.raw_text or "",
                "words": list(p.words or []),
            }
        )
    return page_dicts, f"corr:{corr_count}"


def _resolve_llm_provider(settings: Settings, execution_mode: str) -> Any | None:
    if execution_mode == "deterministic_only":
        return None
    if settings.LLM_PROVIDER == "bedrock" and not settings.AWS_EXECUTION_ENABLED:
        return None
    if settings.LLM_PROVIDER == "mock":
        return None
    try:
        provider = get_llm_provider(settings)
        st = provider.get_status()
        if st.get("available") and st.get("ready"):
            return provider
    except (OSError, RuntimeError, ValueError):
        return None
    return None


def serialize_field(f: DocumentIntelligenceField) -> dict[str, Any]:
    return {
        "id": str(f.id),
        "field_id": str(f.id),
        "intelligence_run_id": str(f.intelligence_run_id),
        "investigation_case_id": str(f.investigation_case_id),
        "document_id": str(f.document_id),
        "document_version_id": str(f.document_version_id),
        "ocr_run_id": str(f.ocr_run_id),
        "field_group": f.field_group,
        "field_name": f.field_name,
        "semantic_role": f.semantic_role,
        "raw_value": f.raw_value,
        "normalized_value": f.normalized_value,
        "human_value": f.human_value,
        "value_type": f.value_type,
        "extraction_method": f.extraction_method,
        "extraction_methods": list(f.extraction_methods or []),
        "page_number": f.page_number,
        "source_word_ids": list(f.source_word_ids or []),
        "supporting_text": f.supporting_text,
        "bounding_regions": list(f.bounding_regions or []),
        "ocr_confidence": float(f.ocr_confidence) if f.ocr_confidence is not None else None,
        "evidence_match_status": f.evidence_match_status,
        "normalization_status": f.normalization_status,
        "review_status": f.review_status,
        "revision": f.revision,
        "uncertainty_reason": f.uncertainty_reason,
        "candidate_spans": list(f.candidate_spans or []),
        "extra": dict(f.extra or {}),
        "created_at": f.created_at.isoformat(),
        "updated_at": f.updated_at.isoformat(),
    }


def serialize_run(run: DocumentIntelligenceRun, *, include_fields: bool = False, fields: list[DocumentIntelligenceField] | None = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": str(run.id),
        "investigation_case_id": str(run.investigation_case_id),
        "document_id": str(run.document_id),
        "document_version_id": str(run.document_version_id),
        "ocr_run_id": str(run.ocr_run_id),
        "model_execution_id": str(run.model_execution_id) if run.model_execution_id else None,
        "source_checksum": run.source_checksum,
        "agent_version": run.agent_version,
        "extraction_rule_version": run.extraction_rule_version,
        "schema_version": run.schema_version,
        "execution_mode": run.execution_mode,
        "cache_key": run.cache_key,
        "cache_hit": run.cache_hit,
        "status": run.status,
        "predicted_category": run.predicted_category,
        "classification_confidence": run.classification_confidence,
        "classification": dict(run.classification_data or {}),
        "canonical_record": dict(run.canonical_record or {}),
        "summary_text": run.summary_text,
        "summary_evidence_field_ids": list(run.summary_evidence_field_ids or []),
        "completeness": dict(run.completeness or {}),
        "coverage": dict(run.coverage or {}),
        "reconciliation": dict(run.reconciliation or {}),
        "stage_timings_ms": dict(run.stage_timings_ms or {}),
        "model_invocations": run.model_invocations,
        "model_valid_json": run.model_valid_json,
        "fallback_used": run.fallback_used,
        "duration_ms": float(run.duration_ms) if run.duration_ms is not None else None,
        "warnings": list(run.warnings or []),
        "error_message": run.error_message,
        "created_at": run.created_at.isoformat(),
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }
    if include_fields:
        data["fields"] = [serialize_field(f) for f in (fields or [])]
    return data


def run_document_intelligence(
    session: Session,
    *,
    document_id: uuid.UUID,
    settings: Settings,
    ocr_run_id: uuid.UUID | None = None,
    execution_mode: str = "hybrid_local_llm",
    force_reprocess: bool = False,
    hide_manifest_labels: bool = True,
    request_id: str | None = None,
) -> tuple[DocumentIntelligenceRun, list[DocumentIntelligenceField], bool]:
    if execution_mode not in {"deterministic_only", "hybrid_local_llm"}:
        raise CaseServiceError(
            "execution_mode must be 'deterministic_only' or 'hybrid_local_llm'.",
            status_code=422,
            error_code="INVALID_EXECUTION_MODE",
        )

    doc = session.get(Document, document_id)
    if doc is None:
        raise CaseServiceError("Document not found.", status_code=404, error_code="DOCUMENT_NOT_FOUND")
    if doc.archived_at is not None:
        raise CaseServiceError("Archived documents are not eligible.", status_code=409, error_code="DOCUMENT_ARCHIVED")

    if ocr_run_id is not None:
        ocr_run = session.execute(
            select(OCRRun).where(
                OCRRun.id == ocr_run_id,
                OCRRun.document_id == doc.id,
                OCRRun.investigation_case_id == doc.investigation_case_id,
            )
        ).scalar_one_or_none()
    else:
        ocr_run = session.execute(
            select(OCRRun)
            .where(
                OCRRun.document_id == doc.id,
                OCRRun.investigation_case_id == doc.investigation_case_id,
                OCRRun.status == "COMPLETED",
            )
            .order_by(OCRRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()

    if ocr_run is None or ocr_run.status != "COMPLETED":
        raise CaseServiceError(
            "A completed OCR run is required before running Document Intelligence.",
            status_code=409,
            error_code="OCR_RUN_REQUIRED",
        )

    page_dicts, corr_rev = _load_ocr_pages(session, ocr_run)
    model_ver = settings.LLM_LOCAL_MODEL if execution_mode == "hybrid_local_llm" else "none"
    cache_key = compute_intelligence_cache_key(
        source_checksum=ocr_run.source_checksum,
        document_version_id=str(ocr_run.document_version_id),
        ocr_run_id=str(ocr_run.id),
        ocr_correction_revision=corr_rev,
        agent_version=AGENT_VERSION_3C,
        extraction_rule_version=EXTRACTION_RULE_VERSION_3C,
        language_configuration=ocr_run.language_configuration or "eng",
        model_version=model_ver,
        prompt_version=PROMPT_VERSION_POC,
        schema_version=INTELLIGENCE_SCHEMA_VERSION_3C,
        execution_mode=execution_mode,
    )

    if not force_reprocess:
        cached = session.execute(
            select(DocumentIntelligenceRun)
            .where(
                DocumentIntelligenceRun.investigation_case_id == doc.investigation_case_id,
                DocumentIntelligenceRun.cache_key == cache_key,
                DocumentIntelligenceRun.status.in_(("COMPLETED", "PARTIAL")),
            )
            .order_by(DocumentIntelligenceRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if cached is not None:
            fields = list(
                session.execute(
                    select(DocumentIntelligenceField)
                    .where(DocumentIntelligenceField.intelligence_run_id == cached.id)
                    .order_by(DocumentIntelligenceField.field_group.asc(), DocumentIntelligenceField.field_name.asc())
                ).scalars()
            )
            return cached, fields, True

    t0 = time.perf_counter()
    llm_provider = _resolve_llm_provider(settings, execution_mode)
    agent = DocumentIntelligenceAgent(
        llm_provider=llm_provider,
        max_output_tokens=240,
        context_limit=settings.LLM_CONTEXT_LENGTH,
    )
    inp = DocumentIntelligenceInput(
        investigation_case_id=doc.investigation_case_id,
        document_id=str(doc.id),
        document_version_id=str(ocr_run.document_version_id),
        ocr_run_id=str(ocr_run.id),
        source_checksum=ocr_run.source_checksum,
        execution_mode=execution_mode,  # type: ignore[arg-type]
        optional_language_hints=(ocr_run.language_configuration or "").split("+"),
        user_declared_category=doc.document_type,
        hide_manifest_labels=hide_manifest_labels,
    )
    result = agent.run(inp, pages=page_dicts, ocr_languages=(ocr_run.language_configuration or "").split("+"))
    dur_ms = round((time.perf_counter() - t0) * 1000, 2)

    job = ProcessingJob(
        investigation_case_id=doc.investigation_case_id,
        job_type="document_intelligence_3c",
        status=result.status.lower(),
        current_step="completed",
        progress=100 if result.status in {"COMPLETED", "PARTIAL"} else 0,
        idempotency_key=f"intel-{ocr_run.id}-{uuid.uuid4().hex[:12]}",
        metadata_json={"agent_version": AGENT_VERSION_3C, "execution_mode": execution_mode},
        completed_at=_utcnow(),
    )
    session.add(job)
    session.flush()

    run = DocumentIntelligenceRun(
        investigation_case_id=doc.investigation_case_id,
        document_id=doc.id,
        document_version_id=ocr_run.document_version_id,
        ocr_run_id=ocr_run.id,
        processing_job_id=job.id,
        source_checksum=ocr_run.source_checksum,
        agent_version=result.agent_version,
        extraction_rule_version=result.extraction_rule_version,
        schema_version=result.schema_version,
        execution_mode=execution_mode,
        cache_key=cache_key,
        cache_hit=False,
        status=result.status,
        predicted_category=result.classification.predicted_category,
        classification_confidence=result.classification.classification_confidence,
        classification_data=result.classification.model_dump(),
        canonical_record=result.canonical_record.model_dump(),
        summary_text=result.summary_text,
        summary_evidence_field_ids=result.summary_evidence_field_ids,
        completeness=result.completeness,
        coverage=result.coverage,
        reconciliation=result.reconciliation,
        stage_timings_ms=result.stage_timings_ms,
        model_invocations=result.model_invocations,
        model_valid_json=result.model_valid_json,
        fallback_used=result.fallback_used,
        duration_ms=Decimal(str(dur_ms)),
        warnings=result.warnings[:30],
        error_message=result.error_message,
        completed_at=_utcnow(),
    )
    session.add(run)
    session.flush()

    field_rows: list[DocumentIntelligenceField] = []
    for fr in result.fields:
        row = DocumentIntelligenceField(
            id=uuid.UUID(fr.field_id),
            intelligence_run_id=run.id,
            investigation_case_id=doc.investigation_case_id,
            document_id=doc.id,
            document_version_id=ocr_run.document_version_id,
            ocr_run_id=ocr_run.id,
            field_group=fr.field_group,
            field_name=fr.field_name,
            semantic_role=fr.semantic_role,
            raw_value=fr.raw_value,
            normalized_value=fr.normalized_value,
            value_type=fr.value_type,
            extraction_method=fr.extraction_method,
            extraction_methods=fr.extraction_methods,
            page_number=fr.page_number,
            source_word_ids=fr.source_word_ids,
            supporting_text=fr.supporting_text,
            bounding_regions=fr.bounding_regions,
            ocr_confidence=Decimal(str(fr.ocr_confidence)) if fr.ocr_confidence is not None else None,
            evidence_match_status=fr.evidence_match_status,
            normalization_status=fr.normalization_status,
            review_status=fr.review_status,
            revision=1,
            uncertainty_reason=fr.uncertainty_reason,
            candidate_spans=fr.candidate_spans,
            extra=fr.extra,
        )
        session.add(row)
        field_rows.append(row)

    record_audit_event(
        session,
        case_id=doc.investigation_case_id,
        event_type="document_intelligence_completed",
        resource_type="document_intelligence_run",
        resource_id=str(run.id),
        action="extract_intelligence",
        request_id=request_id,
        metadata={
            "document_id": str(doc.id),
            "predicted_category": run.predicted_category,
            "status": run.status,
            "field_count": len(field_rows),
            "execution_mode": execution_mode,
        },
    )
    session.flush()
    return run, field_rows, False


def review_intelligence_field(
    session: Session,
    *,
    field_id: uuid.UUID,
    case_id: uuid.UUID | None,
    action: str,
    expected_revision: int,
    new_value: str | None = None,
    reason: str | None = None,
    reviewer: str = "local_investigator",
    request_id: str | None = None,
) -> tuple[DocumentIntelligenceField, DocumentFieldReview]:
    if action not in {"CONFIRM", "CORRECT", "REJECT", "FLAG_UNCERTAIN"}:
        raise CaseServiceError("Invalid review action.", status_code=422, error_code="INVALID_REVIEW_ACTION")

    field = session.get(DocumentIntelligenceField, field_id)
    if field is None or (case_id is not None and field.investigation_case_id != case_id):
        raise CaseServiceError("Field not found.", status_code=404, error_code="FIELD_NOT_FOUND")
    if field.revision != expected_revision:
        raise CaseServiceError(
            f"Revision conflict: expected {expected_revision}, current is {field.revision}.",
            status_code=409,
            error_code="REVISION_CONFLICT",
        )

    prev_status = field.review_status
    prev_val = field.human_value if field.human_value is not None else field.raw_value
    if action == "CONFIRM":
        new_status = "HUMAN_CONFIRMED"
        saved_val = prev_val
    elif action == "CORRECT":
        if not new_value or not new_value.strip():
            raise CaseServiceError("new_value is required for CORRECT.", status_code=422, error_code="VALUE_REQUIRED")
        new_status = "HUMAN_CORRECTED"
        saved_val = new_value.strip()
        field.human_value = saved_val
    elif action == "REJECT":
        new_status = "REJECTED"
        saved_val = prev_val
    else:
        new_status = "REQUIRES_REVIEW"
        saved_val = prev_val

    field.review_status = new_status
    field.revision += 1
    field.updated_at = _utcnow()
    if reason:
        field.uncertainty_reason = reason.strip()

    rev = DocumentFieldReview(
        field_id=field.id,
        investigation_case_id=field.investigation_case_id,
        action=action,
        previous_status=prev_status,
        new_status=new_status,
        previous_value=prev_val,
        new_value=saved_val,
        reason=reason.strip() if reason else None,
        reviewer=reviewer[:128],
    )
    session.add(rev)
    record_audit_event(
        session,
        case_id=field.investigation_case_id,
        event_type="document_field_reviewed",
        resource_type="document_intelligence_field",
        resource_id=str(field.id),
        action=action.lower(),
        request_id=request_id,
        metadata={"new_status": new_status, "revision": field.revision},
    )
    session.flush()
    return field, rev


def get_case_intelligence_summary(session: Session, case_id: uuid.UUID) -> dict[str, Any]:
    docs = list(
        session.execute(
            select(Document).where(
                Document.investigation_case_id == case_id,
                Document.archived_at.is_(None),
            )
        ).scalars()
    )
    doc_rows: list[dict[str, Any]] = []
    processed = successful = partial = failed = 0
    total_unique = total_supported = total_ambig = total_missing = total_reviewed = 0

    for d in docs:
        latest = session.execute(
            select(DocumentIntelligenceRun)
            .where(DocumentIntelligenceRun.document_id == d.id)
            .order_by(DocumentIntelligenceRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if latest is None:
            doc_rows.append(
                {
                    "document_id": str(d.id),
                    "document_name": d.original_filename,
                    "predicted_category": None,
                    "processing_status": "PENDING",
                    "extracted_field_count": 0,
                    "evidence_coverage": None,
                    "review_required_count": 0,
                }
            )
            continue
        processed += 1
        if latest.status == "COMPLETED":
            successful += 1
        elif latest.status == "PARTIAL":
            partial += 1
        elif latest.status == "FAILED":
            failed += 1
        comp = dict(latest.completeness or {})
        u_cnt = int(comp.get("total_unique_candidates", 0))
        s_cnt = int(comp.get("supported_count", 0))
        a_cnt = int(comp.get("ambiguous_count", 0))
        m_cnt = len(comp.get("missing_fields") or [])
        r_cnt = int(comp.get("review_required_count", 0))
        reviewed_n = session.execute(
            select(func.count(DocumentIntelligenceField.id)).where(
                DocumentIntelligenceField.intelligence_run_id == latest.id,
                DocumentIntelligenceField.review_status.in_(("HUMAN_CONFIRMED", "HUMAN_CORRECTED", "REJECTED")),
            )
        ).scalar_one()
        total_unique += u_cnt
        total_supported += s_cnt
        total_ambig += a_cnt
        total_missing += m_cnt
        total_reviewed += int(reviewed_n)

        doc_rows.append(
            {
                "document_id": str(d.id),
                "document_name": d.original_filename,
                "predicted_category": latest.predicted_category,
                "processing_status": latest.status,
                "extracted_field_count": u_cnt,
                "evidence_coverage": round(s_cnt / u_cnt, 4) if u_cnt else 0.0,
                "review_required_count": r_cnt,
                "run_id": str(latest.id),
            }
        )

    return {
        "investigation_case_id": str(case_id),
        "documents_available": len(docs),
        "documents_processed": processed,
        "documents_awaiting": len(docs) - processed,
        "successful_runs": successful,
        "partial_runs": partial,
        "failed_runs": failed,
        "total_unique_candidates": total_unique,
        "evidence_supported_candidates": total_supported,
        "ambiguous_candidates": total_ambig,
        "missing_expected_fields": total_missing,
        "human_reviewed_candidates": total_reviewed,
        "documents": doc_rows,
    }


def export_document_intelligence(
    session: Session,
    *,
    document_id: uuid.UUID,
    case_id: uuid.UUID | None = None,
) -> dict[str, Any]:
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
        raise CaseServiceError("No intelligence run found for document.", status_code=404, error_code="INTELLIGENCE_RUN_NOT_FOUND")
    fields = list(
        session.execute(
            select(DocumentIntelligenceField)
            .where(DocumentIntelligenceField.intelligence_run_id == run.id)
            .order_by(DocumentIntelligenceField.field_group.asc(), DocumentIntelligenceField.field_name.asc())
        ).scalars()
    )
    reviews = list(
        session.execute(
            select(DocumentFieldReview)
            .where(DocumentFieldReview.field_id.in_([f.id for f in fields]))
            .order_by(DocumentFieldReview.created_at.asc())
        ).scalars()
    ) if fields else []

    payload = {
        "document_id": str(doc.id),
        "document_version_id": str(run.document_version_id),
        "classification": run.classification_data,
        "canonical_record": run.canonical_record,
        "summary_text": run.summary_text,
        "summary_evidence_field_ids": run.summary_evidence_field_ids,
        "fields": [serialize_field(f) for f in fields],
        "review_history": [
            {
                "field_id": str(r.field_id),
                "action": r.action,
                "previous_status": r.previous_status,
                "new_status": r.new_status,
                "previous_value": r.previous_value,
                "new_value": r.new_value,
                "reason": r.reason,
                "reviewer": r.reviewer,
                "created_at": r.created_at.isoformat(),
            }
            for r in reviews
        ],
        "metadata": {
            "agent_version": run.agent_version,
            "extraction_rule_version": run.extraction_rule_version,
            "schema_version": run.schema_version,
            "execution_mode": run.execution_mode,
            "status": run.status,
            "completeness": run.completeness,
            "coverage": run.coverage,
            "reconciliation": run.reconciliation,
            "warnings": run.warnings,
            "fallback_used": run.fallback_used,
            "disclaimer": "Evidence-linked research extraction only — NOT legal ownership, title validity, or factual verification.",
        },
    }
    return sanitize_intelligence_export(payload)

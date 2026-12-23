"""Phase 4D Temporal Reasoning persistence, caching, stale detection, review, as-of & export service."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from agents.temporal.agent import TemporalReasoningAgent, query_as_of_date
from agents.temporal.date_normalizer import normalize_multilingual_date
from core.contracts.temporal import (
    TEMPORAL_AGENT_VERSION_4D,
    TEMPORAL_RULE_VERSION_4D,
    TemporalRunInput,
    compute_temporal_cache_key,
)
from core.db.case_service import CaseServiceError, record_audit_event
from core.db.discrepancy_service import latest_reasoning_run
from core.db.models.discrepancy import DiscrepancyFinding
from core.db.models.intelligence import DocumentIntelligenceField, DocumentIntelligenceRun
from core.db.models.investigation import Document, InvestigationCase
from core.db.models.temporal import (
    TemporalAnalysisRun,
    TemporalEvent,
    TemporalEventReview,
    TemporalReconciliation,
    TemporalRelationship,
)
from knowledge.graph.contracts import csv_safe


def _utcnow() -> datetime:
    return datetime.now(UTC)


def serialize_temporal_run(run: TemporalAnalysisRun) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "investigation_case_id": str(run.investigation_case_id),
        "agent_version": run.agent_version,
        "rule_version": run.rule_version,
        "cache_key": run.cache_key,
        "cache_hit": run.cache_hit,
        "is_stale": run.is_stale,
        "status": run.status,
        "summary": dict(run.summary or {}),
        "temporal_observations": list(run.temporal_observations or []),
        "duration_ms": float(run.duration_ms) if run.duration_ms is not None else None,
        "warnings": list(run.warnings or []),
        "created_at": run.created_at.isoformat(),
    }


def serialize_temporal_event(ev: TemporalEvent) -> dict[str, Any]:
    return {
        "id": str(ev.id),
        "event_id": ev.event_key,
        "temporal_run_id": str(ev.temporal_run_id),
        "investigation_case_id": str(ev.investigation_case_id),
        "fingerprint": ev.fingerprint,
        "event_type": ev.event_type,
        "title": ev.title,
        "raw_date": ev.raw_date,
        "normalized_date": ev.normalized_date,
        "earliest_date": ev.earliest_date,
        "latest_date": ev.latest_date,
        "date_precision": ev.date_precision,
        "date_semantic_role": ev.date_semantic_role,
        "source_document_id": ev.source_document_id,
        "source_document_version_id": ev.source_document_version_id,
        "source_intelligence_run_id": ev.source_intelligence_run_id,
        "source_field_ids": list(ev.source_field_ids or []),
        "source_page": ev.source_page,
        "ocr_word_ids": list(ev.ocr_word_ids or []),
        "evidence_text": ev.evidence_text,
        "related_person_names": list(ev.related_person_names or []),
        "related_parcel_refs": list(ev.related_parcel_refs or []),
        "party_roles": list(ev.party_roles or []),
        "extraction_method": ev.extraction_method,
        "evidence_strength": ev.evidence_strength,
        "review_status": ev.review_status,
        "inference_status": ev.inference_status,
        "uncertainty_reasons": list(ev.uncertainty_reasons or []),
        "document_issue_date": ev.document_issue_date,
        "revision": ev.revision,
        "created_at": ev.created_at.isoformat(),
        "updated_at": ev.updated_at.isoformat(),
    }


def serialize_temporal_relationship(rel: TemporalRelationship) -> dict[str, Any]:
    return {
        "id": str(rel.id),
        "relationship_id": rel.relationship_key,
        "source_event_id": rel.source_event_key,
        "target_event_id": rel.target_event_key,
        "relationship_type": rel.relationship_type,
        "duration_days_min": rel.duration_days_min,
        "duration_days_max": rel.duration_days_max,
        "is_definite": rel.is_definite,
        "explanation": rel.explanation,
    }


def serialize_temporal_reconciliation(rec: TemporalReconciliation) -> dict[str, Any]:
    return {
        "id": str(rec.id),
        "finding_id": rec.finding_id,
        "rule_id": rec.rule_id,
        "reconciliation_state": rec.reconciliation_state,
        "explanation": rec.explanation,
        "supporting_event_ids": list(rec.supporting_event_ids or []),
        "original_severity": rec.original_severity,
        "recommended_priority": rec.recommended_priority,
    }


def latest_temporal_run(session: Session, case_id: uuid.UUID) -> TemporalAnalysisRun | None:
    return session.execute(
        select(TemporalAnalysisRun)
        .where(TemporalAnalysisRun.investigation_case_id == case_id)
        .order_by(TemporalAnalysisRun.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def _gather_case_temporal_inputs(
    session: Session,
    case: InvestigationCase,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], list[str], list[str]]:
    docs = list(
        session.execute(
            select(Document).where(Document.investigation_case_id == case.id, Document.archived_at.is_(None))
        ).scalars()
    )
    docs_payload: list[dict[str, Any]] = []
    ver_ids: list[str] = []
    intel_ids: list[str] = []

    for d in docs:
        ir = session.execute(
            select(DocumentIntelligenceRun)
            .where(
                DocumentIntelligenceRun.document_id == d.id,
                DocumentIntelligenceRun.investigation_case_id == case.id,
                DocumentIntelligenceRun.status.in_(("COMPLETED", "PARTIAL")),
            )
            .order_by(DocumentIntelligenceRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        fields_out: list[dict[str, Any]] = []
        if ir is not None:
            intel_ids.append(str(ir.id))
            ver_ids.append(str(ir.document_version_id))
            rows = list(
                session.execute(
                    select(DocumentIntelligenceField).where(
                        DocumentIntelligenceField.intelligence_run_id == ir.id,
                        DocumentIntelligenceField.investigation_case_id == case.id,
                    )
                ).scalars()
            )
            for f in rows:
                fields_out.append(
                    {
                        "field_id": str(f.id),
                        "field_group": f.field_group,
                        "field_name": f.field_name,
                        "semantic_role": f.semantic_role,
                        "raw_value": f.human_value or f.raw_value,
                        "normalized_value": f.normalized_value,
                        "page_number": f.page_number,
                        "source_word_ids": list(f.source_word_ids or []),
                        "supporting_text": f.supporting_text or "",
                        "extraction_method": f.extraction_method,
                        "evidence_match_status": f.evidence_match_status,
                    }
                )
        docs_payload.append(
            {
                "document_id": str(d.id),
                "document_version_id": str(ir.document_version_id) if ir else None,
                "intelligence_run_id": str(ir.id) if ir else None,
                "document_name": d.original_filename,
                "fields": fields_out,
            }
        )

    prior_findings: list[dict[str, Any]] = []
    finding_revs: list[str] = []
    rr = latest_reasoning_run(session, case.id)
    if rr is not None:
        frows = list(
            session.execute(
                select(DiscrepancyFinding).where(
                    DiscrepancyFinding.reasoning_run_id == rr.id,
                    DiscrepancyFinding.investigation_case_id == case.id,
                )
            ).scalars()
        )
        for f in frows:
            finding_revs.append(f"{f.id}:r{f.revision}")
            prior_findings.append(
                {
                    "id": str(f.id),
                    "rule_id": f.rule_id,
                    "title": f.title,
                    "severity": f.severity,
                    "source_document_ids": list(f.source_document_ids or []),
                }
            )
    return docs_payload, prior_findings, ver_ids, intel_ids, finding_revs


def run_case_temporal_analysis(
    session: Session,
    *,
    case_id: uuid.UUID,
    force_reprocess: bool = False,
    request_id: str | None = None,
) -> tuple[TemporalAnalysisRun, bool]:
    case = session.get(InvestigationCase, case_id)
    if case is None:
        raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")

    docs_payload, prior_findings, ver_ids, intel_ids, finding_revs = _gather_case_temporal_inputs(session, case)
    cache_key = compute_temporal_cache_key(
        case_id=str(case.id),
        document_version_ids=ver_ids,
        intelligence_run_ids=intel_ids,
        finding_revisions=finding_revs,
    )

    if not force_reprocess:
        existing = session.execute(
            select(TemporalAnalysisRun)
            .where(
                TemporalAnalysisRun.investigation_case_id == case.id,
                TemporalAnalysisRun.cache_key == cache_key,
                TemporalAnalysisRun.is_stale.is_(False),
                TemporalAnalysisRun.status.in_(("COMPLETED", "PARTIAL")),
            )
            .order_by(TemporalAnalysisRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if existing is not None:
            return existing, True

    agent = TemporalReasoningAgent()
    result = agent.run(
        TemporalRunInput(investigation_case_id=case.id),
        docs_payload=docs_payload,
        prior_findings=prior_findings,
    )

    # Mark older runs stale
    older = list(
        session.execute(
            select(TemporalAnalysisRun).where(
                TemporalAnalysisRun.investigation_case_id == case.id,
                TemporalAnalysisRun.is_stale.is_(False),
            )
        ).scalars()
    )
    for r in older:
        r.is_stale = True

    run = TemporalAnalysisRun(
        investigation_case_id=case.id,
        agent_version=TEMPORAL_AGENT_VERSION_4D,
        rule_version=TEMPORAL_RULE_VERSION_4D,
        cache_key=cache_key,
        cache_hit=False,
        is_stale=False,
        status=result.status,
        summary=result.summary,
        temporal_observations=result.temporal_observations,
        duration_ms=Decimal(str(round(result.duration_ms, 3))),
        warnings=result.warnings,
    )
    session.add(run)
    session.flush()

    for ev in result.events:
        session.add(
            TemporalEvent(
                temporal_run_id=run.id,
                investigation_case_id=case.id,
                event_key=ev.event_id,
                fingerprint=ev.fingerprint,
                event_type=ev.event_type,
                title=ev.title[:256],
                raw_date=ev.raw_date[:128] if ev.raw_date else None,
                normalized_date=ev.normalized_date,
                earliest_date=ev.earliest_date,
                latest_date=ev.latest_date,
                date_precision=ev.date_precision,
                date_semantic_role=ev.date_semantic_role,
                source_document_id=ev.source_document_id,
                source_document_version_id=ev.source_document_version_id,
                source_intelligence_run_id=ev.source_intelligence_run_id,
                source_field_ids=ev.source_field_ids,
                source_page=ev.source_page,
                ocr_word_ids=ev.ocr_word_ids,
                evidence_text=ev.evidence_text,
                related_person_names=ev.related_person_names,
                related_parcel_refs=ev.related_parcel_refs,
                party_roles=ev.party_roles,
                extraction_method=ev.extraction_method,
                evidence_strength=ev.evidence_strength,
                review_status=ev.review_status,
                inference_status=ev.inference_status,
                uncertainty_reasons=ev.uncertainty_reasons,
                document_issue_date=ev.document_issue_date,
            )
        )

    for rel in result.relationships:
        session.add(
            TemporalRelationship(
                temporal_run_id=run.id,
                investigation_case_id=case.id,
                relationship_key=rel.relationship_id,
                source_event_key=rel.source_event_id,
                target_event_key=rel.target_event_id,
                relationship_type=rel.relationship_type,
                duration_days_min=rel.duration_days_min,
                duration_days_max=rel.duration_days_max,
                is_definite=rel.is_definite,
                explanation=rel.explanation,
            )
        )

    for rec in result.reconciliations:
        session.add(
            TemporalReconciliation(
                temporal_run_id=run.id,
                investigation_case_id=case.id,
                finding_id=rec.finding_id,
                rule_id=rec.rule_id,
                reconciliation_state=rec.reconciliation_state,
                explanation=rec.explanation,
                supporting_event_ids=rec.supporting_event_ids,
                original_severity=rec.original_severity,
                recommended_priority=rec.recommended_priority,
            )
        )

    session.flush()
    record_audit_event(
        session,
        case_id=case.id,
        event_type="temporal_run_completed",
        resource_type="temporal_analysis_run",
        resource_id=str(run.id),
        action="temporal_run",
        request_id=request_id,
        metadata={"events": len(result.events), "relationships": len(result.relationships), "reconciliations": len(result.reconciliations)},
    )
    return run, False


_REVIEW_ACTION_TO_STATUS = {
    "CONFIRM_EVENT": "CONFIRMED_EVENT",
    "FLAG_DATE_AMBIGUOUS": "DATE_AMBIGUOUS",
    "MARK_DATE_ERROR": "DATE_ERROR",
    "REOPEN": "OPEN",
}


def review_temporal_event(
    session: Session,
    *,
    case_id: uuid.UUID,
    event_id: uuid.UUID,
    action: str,
    expected_revision: int,
    comment: str | None = None,
    reviewer: str = "local_investigator",
    request_id: str | None = None,
) -> tuple[TemporalEvent, TemporalEventReview]:
    ev = session.execute(
        select(TemporalEvent).where(
            TemporalEvent.id == event_id,
            TemporalEvent.investigation_case_id == case_id,
        )
    ).scalar_one_or_none()
    if ev is None:
        raise CaseServiceError("Temporal event not found.", status_code=404, error_code="EVENT_NOT_FOUND")
    if action not in _REVIEW_ACTION_TO_STATUS:
        raise CaseServiceError(f"Unsupported review action '{action}'.", status_code=422, error_code="INVALID_REVIEW_ACTION")
    if ev.revision != expected_revision:
        raise CaseServiceError(
            f"Stale revision: expected {expected_revision}, current is {ev.revision}.",
            status_code=409,
            error_code="STALE_REVISION",
        )
    prev_status = ev.review_status
    new_status = _REVIEW_ACTION_TO_STATUS[action]
    ev.review_status = new_status
    ev.revision += 1
    ev.updated_at = _utcnow()

    hist = TemporalEventReview(
        event_id=ev.id,
        investigation_case_id=case_id,
        action=action,
        previous_status=prev_status,
        new_status=new_status,
        comment=comment,
        reviewer=reviewer,
    )
    session.add(hist)
    session.flush()
    record_audit_event(
        session,
        case_id=case_id,
        event_type="temporal_event_reviewed",
        resource_type="temporal_event",
        resource_id=str(ev.id),
        action=action,
        request_id=request_id,
        metadata={"previous_status": prev_status, "new_status": new_status, "reviewer": reviewer},
    )
    return ev, hist


def compute_as_of_view(session: Session, case_id: uuid.UUID, cutoff_iso: str) -> dict[str, Any]:
    run = latest_temporal_run(session, case_id)
    if run is None:
        return {"has_run": False, "cutoff_date": cutoff_iso, "events_occurred_by_date": [], "records_issued_by_date": [], "retrospective_later_records": [], "uncertain_inclusion": [], "excluded_future": []}
    events = [
        serialize_temporal_event(ev)
        for ev in session.execute(select(TemporalEvent).where(TemporalEvent.temporal_run_id == run.id)).scalars()
    ]
    res = query_as_of_date(events, cutoff_iso)
    if "error" in res:
        raise CaseServiceError(res["error"], status_code=422, error_code="INVALID_DATE")
    res["has_run"] = True
    res["temporal_run_id"] = str(run.id)
    return res


def compare_two_dates(date_a: str, date_b: str) -> dict[str, Any]:
    na = normalize_multilingual_date(date_a)
    nb = normalize_multilingual_date(date_b)
    if not na.earliest_date or not na.latest_date or not nb.earliest_date or not nb.latest_date:
        return {"date_a": na.model_dump(), "date_b": nb.model_dump(), "relation": "ORDER_UNDETERMINED", "duration_days_min": None, "duration_days_max": None}
    a_lo, a_hi = date.fromisoformat(na.earliest_date), date.fromisoformat(na.latest_date)
    b_lo, b_hi = date.fromisoformat(nb.earliest_date), date.fromisoformat(nb.latest_date)
    if a_lo == a_hi == b_lo == b_hi:
        rel, dmin, dmax = "SAME_DAY", 0, 0
    elif a_hi < b_lo:
        rel, dmin, dmax = "BEFORE", (b_lo - a_hi).days, (b_hi - a_lo).days
    elif b_hi < a_lo:
        rel, dmin, dmax = "AFTER", (a_lo - b_hi).days, (a_hi - b_lo).days
    else:
        rel, dmin, dmax = "OVERLAPS", None, None
    return {"date_a": na.model_dump(), "date_b": nb.model_dump(), "relation": rel, "duration_days_min": dmin, "duration_days_max": dmax}


def export_timeline_csv(events: list[TemporalEvent]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "event_id",
            "event_type",
            "title",
            "raw_date",
            "normalized_date",
            "earliest_date",
            "latest_date",
            "date_precision",
            "date_semantic_role",
            "source_document_id",
            "source_page",
            "review_status",
            "inference_status",
        ]
    )
    for ev in events:
        writer.writerow(
            [
                csv_safe(str(ev.id)),
                csv_safe(ev.event_type),
                csv_safe(ev.title),
                csv_safe(ev.raw_date or ""),
                csv_safe(ev.normalized_date or ""),
                csv_safe(ev.earliest_date or ""),
                csv_safe(ev.latest_date or ""),
                csv_safe(ev.date_precision),
                csv_safe(ev.date_semantic_role),
                csv_safe(ev.source_document_id),
                ev.source_page,
                csv_safe(ev.review_status),
                csv_safe(ev.inference_status),
            ]
        )
    return buf.getvalue()

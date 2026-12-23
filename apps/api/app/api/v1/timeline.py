"""Phase 4D FastAPI routes for Temporal Reasoning Agent, Timeline, As-of Date & Review History."""

from __future__ import annotations

import json
import uuid
from typing import Annotated, Any

from app.api.v1.cases import _handle_service_exc
from app.configuration.dependencies import get_settings
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from core.configuration.settings import Settings
from core.db.case_service import CaseServiceError
from core.db.models.investigation import InvestigationCase
from core.db.models.temporal import (
    TemporalAnalysisRun,
    TemporalEvent,
    TemporalEventReview,
    TemporalReconciliation,
    TemporalRelationship,
)
from core.db.session import session_scope
from core.db.temporal_service import (
    compare_two_dates,
    compute_as_of_view,
    export_timeline_csv,
    latest_temporal_run,
    review_temporal_event,
    run_case_temporal_analysis,
    serialize_temporal_event,
    serialize_temporal_reconciliation,
    serialize_temporal_relationship,
    serialize_temporal_run,
)

timeline_router = APIRouter(prefix="/api/v1", tags=["timeline"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="PostgreSQL not configured.")
    return settings.DATABASE_URL


class RunTimelineIn(BaseModel):
    force_reprocess: bool = False


class EventReviewIn(BaseModel):
    action: str = Field(min_length=1, max_length=32)
    expected_revision: int = Field(ge=1)
    comment: str | None = Field(default=None, max_length=2000)
    reviewer: str = Field(default="local_investigator", max_length=128)


@timeline_router.post("/cases/{case_id}/timeline/run", summary="Run Temporal Reasoning Agent for a case")
def post_run_timeline(case_id: uuid.UUID, payload: RunTimelineIn, request: Request, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            run, hit = run_case_temporal_analysis(
                session,
                case_id=case_id,
                force_reprocess=payload.force_reprocess,
                request_id=req_id,
            )
            data = serialize_temporal_run(run)
            data["cache_hit"] = hit
            return data
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@timeline_router.get("/cases/{case_id}/timeline/runs", summary="List temporal reasoning runs for a case")
def get_timeline_runs(case_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            rows = list(
                session.execute(
                    select(TemporalAnalysisRun)
                    .where(TemporalAnalysisRun.investigation_case_id == case_id)
                    .order_by(TemporalAnalysisRun.created_at.desc())
                ).scalars()
            )
            return [serialize_temporal_run(r) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@timeline_router.get("/cases/{case_id}/timeline/summary", summary="Get temporal timeline summary for a case")
def get_timeline_summary(case_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_temporal_run(session, case_id)
            if run is None:
                return {"investigation_case_id": str(case_id), "has_run": False, "summary": {}}
            return {
                "investigation_case_id": str(case_id),
                "has_run": True,
                "run": serialize_temporal_run(run),
                "summary": dict(run.summary or {}),
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@timeline_router.get("/cases/{case_id}/timeline", summary="Get chronological timeline events for a case")
def get_timeline(
    case_id: uuid.UUID,
    settings: Config,
    event_type: Annotated[str | None, Query()] = None,
    precision: Annotated[str | None, Query()] = None,
    review_status: Annotated[str | None, Query()] = None,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_temporal_run(session, case_id)
            if run is None:
                return {"investigation_case_id": str(case_id), "has_run": False, "dated_events": [], "undated_events": [], "total": 0, "is_stale": False, "summary": {}, "temporal_observations": []}
            stmt = select(TemporalEvent).where(TemporalEvent.temporal_run_id == run.id)
            if event_type:
                stmt = stmt.where(TemporalEvent.event_type == event_type)
            if precision:
                stmt = stmt.where(TemporalEvent.date_precision == precision)
            if review_status:
                stmt = stmt.where(TemporalEvent.review_status == review_status)
            rows = list(session.execute(stmt.order_by(TemporalEvent.earliest_date.asc().nulls_last(), TemporalEvent.created_at.asc())).scalars())
            dated = [serialize_temporal_event(r) for r in rows if r.earliest_date]
            undated = [serialize_temporal_event(r) for r in rows if not r.earliest_date]
            return {
                "investigation_case_id": str(case_id),
                "has_run": True,
                "run_id": str(run.id),
                "is_stale": run.is_stale,
                "summary": dict(run.summary or {}),
                "temporal_observations": list(run.temporal_observations or []),
                "dated_events": dated,
                "undated_events": undated,
                "total": len(rows),
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@timeline_router.get("/cases/{case_id}/timeline/relationships", summary="List temporal relationships for a case")
def get_timeline_relationships(case_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_temporal_run(session, case_id)
            if run is None:
                return {"items": [], "total": 0}
            rows = list(
                session.execute(
                    select(TemporalRelationship).where(TemporalRelationship.temporal_run_id == run.id)
                ).scalars()
            )
            return {"items": [serialize_temporal_relationship(r) for r in rows], "total": len(rows)}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@timeline_router.get("/cases/{case_id}/timeline/reconciliation", summary="List Phase 4C finding temporal reconciliations")
def get_timeline_reconciliation(case_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_temporal_run(session, case_id)
            if run is None:
                return {"items": [], "total": 0}
            rows = list(
                session.execute(
                    select(TemporalReconciliation).where(TemporalReconciliation.temporal_run_id == run.id)
                ).scalars()
            )
            return {"items": [serialize_temporal_reconciliation(r) for r in rows], "total": len(rows)}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@timeline_router.get("/cases/{case_id}/timeline/as-of", summary="As-of Date temporal query")
def get_timeline_as_of(
    case_id: uuid.UUID,
    settings: Config,
    cutoff_date: Annotated[str, Query(alias="date")],
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            return compute_as_of_date_wrapper(session, case_id, cutoff_date)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


def compute_as_of_date_wrapper(session: Any, case_id: uuid.UUID, cutoff_date: str) -> dict[str, Any]:
    return compute_as_of_view(session, case_id, cutoff_date)


@timeline_router.get("/cases/{case_id}/timeline/compare", summary="Compare two date strings with interval bounds")
def get_timeline_compare(
    case_id: uuid.UUID,
    settings: Config,
    date_a: Annotated[str, Query()],
    date_b: Annotated[str, Query()],
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            return compare_two_dates(date_a, date_b)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@timeline_router.get("/cases/{case_id}/timeline/export", summary="Export sanitized timeline events (JSON or CSV)")
def export_timeline(
    case_id: uuid.UUID,
    settings: Config,
    export_format: Annotated[str, Query(alias="format")] = "json",
) -> Response:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_temporal_run(session, case_id)
            events = (
                list(
                    session.execute(
                        select(TemporalEvent)
                        .where(TemporalEvent.temporal_run_id == run.id)
                        .order_by(TemporalEvent.earliest_date.asc().nulls_last())
                    ).scalars()
                )
                if run is not None
                else []
            )
            if export_format.lower() == "csv":
                return Response(
                    content=export_timeline_csv(events),
                    media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="timeline_{case_id}.csv"'},
                )
            payload = {
                "investigation_case_id": str(case_id),
                "run": serialize_temporal_run(run) if run else None,
                "events": [serialize_temporal_event(e) for e in events],
            }
            return Response(
                content=json.dumps(payload, indent=2, ensure_ascii=False),
                media_type="application/json; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="timeline_{case_id}.json"'},
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@timeline_router.get("/cases/{case_id}/timeline/events/{event_id}", summary="Get a single temporal event with review history")
def get_timeline_event(case_id: uuid.UUID, event_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            ev = session.execute(
                select(TemporalEvent).where(
                    TemporalEvent.id == event_id,
                    TemporalEvent.investigation_case_id == case_id,
                )
            ).scalar_one_or_none()
            if ev is None:
                raise CaseServiceError("Temporal event not found.", status_code=404, error_code="EVENT_NOT_FOUND")
            hist = list(
                session.execute(
                    select(TemporalEventReview)
                    .where(TemporalEventReview.event_id == ev.id)
                    .order_by(TemporalEventReview.created_at.desc())
                ).scalars()
            )
            data = serialize_temporal_event(ev)
            data["review_history"] = [
                {
                    "id": str(h.id),
                    "action": h.action,
                    "previous_status": h.previous_status,
                    "new_status": h.new_status,
                    "comment": h.comment,
                    "reviewer": h.reviewer,
                    "created_at": h.created_at.isoformat(),
                }
                for h in hist
            ]
            return data
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@timeline_router.get("/cases/{case_id}/timeline/events/{event_id}/evidence", summary="Get provenance evidence for a temporal event")
def get_timeline_event_evidence(case_id: uuid.UUID, event_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            ev = session.execute(
                select(TemporalEvent).where(
                    TemporalEvent.id == event_id,
                    TemporalEvent.investigation_case_id == case_id,
                )
            ).scalar_one_or_none()
            if ev is None:
                raise CaseServiceError("Temporal event not found.", status_code=404, error_code="EVENT_NOT_FOUND")
            return {
                "event_id": str(ev.id),
                "source_document_id": ev.source_document_id,
                "source_document_version_id": ev.source_document_version_id,
                "source_intelligence_run_id": ev.source_intelligence_run_id,
                "source_field_ids": list(ev.source_field_ids or []),
                "source_page": ev.source_page,
                "ocr_word_ids": list(ev.ocr_word_ids or []),
                "evidence_text": ev.evidence_text,
                "evidence_strength": ev.evidence_strength,
                "extraction_method": ev.extraction_method,
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@timeline_router.post("/cases/{case_id}/timeline/events/{event_id}/review", summary="Record human review for a temporal event")
def post_review_timeline_event(
    case_id: uuid.UUID,
    event_id: uuid.UUID,
    payload: EventReviewIn,
    request: Request,
    settings: Config,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            ev, hist = review_temporal_event(
                session,
                case_id=case_id,
                event_id=event_id,
                action=payload.action,
                expected_revision=payload.expected_revision,
                comment=payload.comment,
                reviewer=payload.reviewer,
                request_id=req_id,
            )
            return {
                "event": serialize_temporal_event(ev),
                "review": {
                    "id": str(hist.id),
                    "action": hist.action,
                    "previous_status": hist.previous_status,
                    "new_status": hist.new_status,
                    "comment": hist.comment,
                    "reviewer": hist.reviewer,
                    "created_at": hist.created_at.isoformat(),
                },
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc

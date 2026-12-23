"""Phase 5C FastAPI routes for Investigation Reports, Citations, Lineage, Integrity, Comparison & Exports."""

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
from core.db.models.report import (
    InvestigationReport,
    InvestigationReportAction,
    InvestigationReportReview,
)
from core.db.report_service import (
    compare_reports,
    export_report_citations_csv,
    export_report_html,
    generate_case_report,
    review_report,
    serialize_report,
)
from core.db.session import session_scope

reports_router = APIRouter(prefix="/api/v1", tags=["reports"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="PostgreSQL not configured.")
    return settings.DATABASE_URL


class GenerateReportIn(BaseModel):
    force_new_version: bool = False


class ReportReviewIn(BaseModel):
    action: str = Field(min_length=1, max_length=32)
    expected_revision: int = Field(ge=1)
    comment: str | None = Field(default=None, max_length=2000)
    reviewer: str = Field(default="local_investigator", max_length=128)


class ActionUpdateIn(BaseModel):
    status: str = Field(min_length=1, max_length=32)
    comment: str | None = Field(default=None, max_length=1000)


@reports_router.post("/cases/{case_id}/reports/generate", summary="Generate versioned investigation report")
def post_generate_report(case_id: uuid.UUID, payload: GenerateReportIn, request: Request, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            rep, reused = generate_case_report(session, case_id=case_id, force_new_version=payload.force_new_version, request_id=req_id)
            data = serialize_report(rep, include_payload=True)
            data["idempotent_reuse"] = reused
            return data
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@reports_router.get("/cases/{case_id}/reports", summary="List report versions for a case")
def list_reports(case_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            rows = list(session.execute(select(InvestigationReport).where(InvestigationReport.investigation_case_id == case_id).order_by(InvestigationReport.version_number.desc())).scalars())
            return [serialize_report(r) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@reports_router.get("/cases/{case_id}/reports/latest", summary="Get latest report snapshot for a case")
def get_latest_report(case_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            rep = session.execute(select(InvestigationReport).where(InvestigationReport.investigation_case_id == case_id).order_by(InvestigationReport.version_number.desc()).limit(1)).scalar_one_or_none()
            if rep is None:
                return {"has_report": False, "report": None}
            return {"has_report": True, "report": serialize_report(rep, include_payload=True)}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@reports_router.get("/cases/{case_id}/reports/compare", summary="Compare two report versions")
def get_report_compare(
    case_id: uuid.UUID,
    settings: Config,
    report_a: Annotated[uuid.UUID, Query()],
    report_b: Annotated[uuid.UUID, Query()],
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            a = session.get(InvestigationReport, report_a)
            b = session.get(InvestigationReport, report_b)
            if not a or not b or a.investigation_case_id != case_id or b.investigation_case_id != case_id:
                raise CaseServiceError("Report not found for comparison.", status_code=404, error_code="REPORT_NOT_FOUND")
            return compare_reports(a, b)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@reports_router.get("/cases/{case_id}/reports/{report_id}", summary="Get a specific report version")
def get_report_detail(case_id: uuid.UUID, report_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            rep = session.get(InvestigationReport, report_id)
            if rep is None or rep.investigation_case_id != case_id:
                raise CaseServiceError("Report not found.", status_code=404, error_code="REPORT_NOT_FOUND")
            return serialize_report(rep, include_payload=True)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@reports_router.get("/cases/{case_id}/reports/{report_id}/integrity", summary="Check report integrity hashes")
def get_report_integrity(case_id: uuid.UUID, report_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            rep = session.get(InvestigationReport, report_id)
            if rep is None or rep.investigation_case_id != case_id:
                raise CaseServiceError("Report not found.", status_code=404, error_code="REPORT_NOT_FOUND")
            return {
                "report_id": str(rep.id),
                "report_number": rep.report_number,
                "version_number": rep.version_number,
                "input_fingerprint": rep.input_fingerprint,
                "content_hash": rep.content_hash,
                "is_stale": rep.is_stale,
                "citation_validation": dict(rep.citation_validation or {}),
                "note": "SHA-256 content hash verifies integrity only; it is not a legal digital signature.",
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@reports_router.get("/cases/{case_id}/reports/{report_id}/actions", summary="List report action checklist items")
def get_report_actions(case_id: uuid.UUID, report_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            rep = session.get(InvestigationReport, report_id)
            if rep is None or rep.investigation_case_id != case_id:
                raise CaseServiceError("Report not found.", status_code=404, error_code="REPORT_NOT_FOUND")
            rows = list(session.execute(select(InvestigationReportAction).where(InvestigationReportAction.report_id == report_id)).scalars())
            return [
                {
                    "id": str(a.id),
                    "action_key": a.action_key,
                    "priority": a.priority,
                    "title": a.title,
                    "rationale": a.rationale,
                    "linked_finding_ids": list(a.linked_finding_ids or []),
                    "linked_document_ids": list(a.linked_document_ids or []),
                    "source_link": a.source_link,
                    "status": a.status,
                    "comment": a.comment,
                }
                for a in rows
            ]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@reports_router.post("/cases/{case_id}/reports/{report_id}/review", summary="Record human review on a report")
def post_review_report(case_id: uuid.UUID, report_id: uuid.UUID, payload: ReportReviewIn, request: Request, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            rep, hist = review_report(session, case_id=case_id, report_id=report_id, action=payload.action, expected_revision=payload.expected_revision, comment=payload.comment, reviewer=payload.reviewer, request_id=req_id)
            return {
                "report": serialize_report(rep),
                "review": {"id": str(hist.id), "action": hist.action, "previous_status": hist.previous_status, "new_status": hist.new_status, "comment": hist.comment, "reviewer": hist.reviewer, "created_at": hist.created_at.isoformat()},
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@reports_router.get("/cases/{case_id}/reports/{report_id}/history", summary="List report review history")
def get_report_history(case_id: uuid.UUID, report_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            rep = session.get(InvestigationReport, report_id)
            if rep is None or rep.investigation_case_id != case_id:
                raise CaseServiceError("Report not found.", status_code=404, error_code="REPORT_NOT_FOUND")
            rows = list(session.execute(select(InvestigationReportReview).where(InvestigationReportReview.report_id == report_id).order_by(InvestigationReportReview.created_at.desc())).scalars())
            return [{"id": str(h.id), "action": h.action, "previous_status": h.previous_status, "new_status": h.new_status, "comment": h.comment, "reviewer": h.reviewer, "created_at": h.created_at.isoformat()} for h in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@reports_router.get("/cases/{case_id}/reports/{report_id}/export", summary="Export report (json, csv citations, or printable html)")
def export_report(
    case_id: uuid.UUID,
    report_id: uuid.UUID,
    settings: Config,
    export_format: Annotated[str, Query(alias="format")] = "json",
) -> Response:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            rep = session.get(InvestigationReport, report_id)
            if rep is None or rep.investigation_case_id != case_id:
                raise CaseServiceError("Report not found.", status_code=404, error_code="REPORT_NOT_FOUND")
            fmt = export_format.lower()
            if fmt == "csv":
                return Response(content=export_report_citations_csv(rep), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{rep.report_number}_citations.csv"'})
            if fmt == "html":
                return Response(content=export_report_html(rep), media_type="text/html; charset=utf-8")
            return Response(content=json.dumps(serialize_report(rep, include_payload=True), indent=2, ensure_ascii=False), media_type="application/json; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{rep.report_number}.json"'})
    except Exception as exc:
        raise _handle_service_exc(exc) from exc

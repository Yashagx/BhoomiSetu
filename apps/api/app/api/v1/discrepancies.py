"""Phase 4C FastAPI routes for Cross-Document Reasoning, Discrepancies, Review History, and Exports."""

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
from core.db.discrepancy_service import (
    export_discrepancies_csv,
    filter_findings_stmt,
    latest_reasoning_run,
    review_finding,
    run_case_reasoning,
    serialize_finding,
    serialize_run,
)
from core.db.models.discrepancy import DiscrepancyFinding, FindingReviewHistory, ReasoningRun
from core.db.models.investigation import InvestigationCase
from core.db.session import session_scope

discrepancies_router = APIRouter(prefix="/api/v1", tags=["discrepancies"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="PostgreSQL not configured.")
    return settings.DATABASE_URL


class RunReasoningIn(BaseModel):
    selected_document_ids: list[str] = Field(default_factory=list)
    rounding_tolerance_pct: float = Field(default=1.0, ge=0.0, le=10.0)
    force_reprocess: bool = False


class FindingReviewIn(BaseModel):
    action: str = Field(min_length=1, max_length=32)
    expected_revision: int = Field(ge=1)
    comment: str | None = Field(default=None, max_length=2000)
    reviewer: str = Field(default="local_investigator", max_length=128)


@discrepancies_router.post("/cases/{case_id}/reasoning/run", summary="Run Cross-Document Reasoning Agent")
def post_run_reasoning(case_id: uuid.UUID, payload: RunReasoningIn, request: Request, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            run, hit = run_case_reasoning(
                session,
                case_id=case_id,
                selected_document_ids=payload.selected_document_ids or None,
                rounding_tolerance_pct=payload.rounding_tolerance_pct,
                force_reprocess=payload.force_reprocess,
                request_id=req_id,
            )
            data = serialize_run(run)
            data["cache_hit"] = hit
            return data
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@discrepancies_router.get("/cases/{case_id}/reasoning/runs", summary="List reasoning runs for a case")
def get_reasoning_runs(case_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            rows = list(
                session.execute(
                    select(ReasoningRun).where(ReasoningRun.investigation_case_id == case_id).order_by(ReasoningRun.created_at.desc())
                ).scalars()
            )
            return [serialize_run(r) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@discrepancies_router.get("/cases/{case_id}/reasoning/summary", summary="Get reasoning summary for a case")
def get_reasoning_summary(case_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_reasoning_run(session, case_id)
            if run is None:
                return {"investigation_case_id": str(case_id), "has_run": False, "summary": {}}
            findings = list(session.execute(select(DiscrepancyFinding).where(DiscrepancyFinding.reasoning_run_id == run.id)).scalars())
            return {
                "investigation_case_id": str(case_id),
                "has_run": True,
                "run": serialize_run(run),
                "summary": {
                    **dict(run.summary or {}),
                    "open_count": sum(1 for f in findings if f.review_status == "OPEN"),
                    "missing_evidence_count": sum(1 for f in findings if f.classification == "MISSING_EVIDENCE"),
                    "extraction_uncertainty_count": sum(1 for f in findings if f.classification == "EXTRACTION_UNCERTAINTY"),
                },
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@discrepancies_router.get("/cases/{case_id}/discrepancies", summary="List discrepancy findings for a case")
def list_discrepancies(
    case_id: uuid.UUID,
    settings: Config,
    category: Annotated[str | None, Query()] = None,
    severity: Annotated[str | None, Query()] = None,
    review_status: Annotated[str | None, Query()] = None,
    rule_id: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_reasoning_run(session, case_id)
            if run is None:
                return {"items": [], "total": 0, "page": page, "page_size": page_size, "is_stale": False}
            stmt = filter_findings_stmt(
                run.id,
                category=category,
                severity=severity,
                review_status=review_status,
                rule_id=rule_id,
                search=search,
            )
            rows = list(session.execute(stmt.order_by(DiscrepancyFinding.created_at.desc())).scalars())
            total = len(rows)
            sliced = rows[(page - 1) * page_size : page * page_size]
            return {"items": [serialize_finding(f) for f in sliced], "total": total, "page": page, "page_size": page_size, "is_stale": run.is_stale}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@discrepancies_router.get("/cases/{case_id}/discrepancies/export", summary="Export sanitized discrepancy findings (JSON or CSV)")
def export_discrepancies(
    case_id: uuid.UUID,
    settings: Config,
    export_format: Annotated[str, Query(alias="format")] = "json",
) -> Response:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_reasoning_run(session, case_id)
            findings = (
                list(session.execute(select(DiscrepancyFinding).where(DiscrepancyFinding.reasoning_run_id == run.id)).scalars())
                if run
                else []
            )
            if export_format.lower() == "csv":
                return Response(
                    content=export_discrepancies_csv(findings),
                    media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="bhoomisetu-discrepancies-{str(case_id)[:8]}.csv"'},
                )
            body = {
                "investigation_case_id": str(case_id),
                "reasoning_run_id": str(run.id) if run else None,
                "findings": [serialize_finding(f) for f in findings],
                "disclaimer": "Decision-support observations only — NOT legal ownership, fraud, or title conclusions.",
            }
            return Response(
                content=json.dumps(body, ensure_ascii=False, indent=2),
                media_type="application/json; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="bhoomisetu-discrepancies-{str(case_id)[:8]}.json"'},
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@discrepancies_router.get("/cases/{case_id}/discrepancies/{finding_id}", summary="Get discrepancy finding detail")
def get_discrepancy_detail(case_id: uuid.UUID, finding_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            f = session.get(DiscrepancyFinding, finding_id)
            if f is None or f.investigation_case_id != case_id:
                raise CaseServiceError("Finding not found.", status_code=404, error_code="FINDING_NOT_FOUND")
            return serialize_finding(f)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@discrepancies_router.get("/cases/{case_id}/discrepancies/{finding_id}/evidence", summary="Get finding evidence references")
def get_discrepancy_evidence(case_id: uuid.UUID, finding_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    f = get_discrepancy_detail(case_id, finding_id, settings)
    return {
        "finding_id": f["id"],
        "source_document_ids": f["source_document_ids"],
        "supporting_evidence": f["supporting_evidence"],
        "ocr_word_ids": f["ocr_word_ids"],
        "source_page_numbers": f["source_page_numbers"],
    }


@discrepancies_router.get("/cases/{case_id}/discrepancies/{finding_id}/explanation", summary="Get structured investigator explanation")
def get_discrepancy_explanation(case_id: uuid.UUID, finding_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    f = get_discrepancy_detail(case_id, finding_id, settings)
    return {
        "finding_id": f["id"],
        "title": f["title"],
        "explanation_structured": f["explanation_structured"],
        "comparison_calculation": f["comparison_calculation"],
        "alternative_explanations": f["alternative_explanations"],
        "recommended_verification_action": f["recommended_verification_action"],
    }


@discrepancies_router.post("/cases/{case_id}/discrepancies/{finding_id}/review", summary="Submit human review for a finding")
def post_discrepancy_review(case_id: uuid.UUID, finding_id: uuid.UUID, payload: FindingReviewIn, request: Request, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            finding, hist = review_finding(
                session,
                case_id=case_id,
                finding_id=finding_id,
                action=payload.action.upper(),
                expected_revision=payload.expected_revision,
                comment=payload.comment,
                reviewer=payload.reviewer,
                request_id=req_id,
            )
            return {
                "finding": serialize_finding(finding),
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


@discrepancies_router.get("/cases/{case_id}/discrepancies/{finding_id}/history", summary="Get finding review history")
def get_discrepancy_history(case_id: uuid.UUID, finding_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            f = session.get(DiscrepancyFinding, finding_id)
            if f is None or f.investigation_case_id != case_id:
                raise CaseServiceError("Finding not found.", status_code=404, error_code="FINDING_NOT_FOUND")
            revs = list(
                session.execute(
                    select(FindingReviewHistory).where(FindingReviewHistory.finding_id == f.id).order_by(FindingReviewHistory.created_at.asc())
                ).scalars()
            )
            return [
                {
                    "id": str(r.id),
                    "action": r.action,
                    "previous_status": r.previous_status,
                    "new_status": r.new_status,
                    "comment": r.comment,
                    "reviewer": r.reviewer,
                    "created_at": r.created_at.isoformat(),
                }
                for r in revs
            ]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc

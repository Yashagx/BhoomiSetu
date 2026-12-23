"""Phase 5B FastAPI routes for Independent Verification & Critic Agent, Counter-Evidence & Reviews."""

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
from core.db.models.verification import (
    FindingVerification,
    VerificationReviewHistory,
    VerificationRun,
)
from core.db.session import session_scope
from core.db.verification_service import (
    export_verifications_csv,
    latest_verification_run,
    review_finding_verification,
    run_case_verification,
    serialize_finding_verification,
    serialize_verification_run,
)

verification_router = APIRouter(prefix="/api/v1", tags=["verification"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="PostgreSQL not configured.")
    return settings.DATABASE_URL


class RunVerificationIn(BaseModel):
    method: str = Field(default="method_c_full_critic", max_length=32)
    force_reprocess: bool = False


class VerificationReviewIn(BaseModel):
    action: str = Field(min_length=1, max_length=32)
    expected_revision: int = Field(ge=1)
    comment: str | None = Field(default=None, max_length=2000)
    reviewer: str = Field(default="local_investigator", max_length=128)


@verification_router.post("/cases/{case_id}/verification/run", summary="Run independent Verification & Critic Agent")
def post_run_verification(case_id: uuid.UUID, payload: RunVerificationIn, request: Request, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            run, hit = run_case_verification(
                session,
                case_id=case_id,
                method=payload.method,
                force_reprocess=payload.force_reprocess,
                request_id=req_id,
            )
            data = serialize_verification_run(run)
            data["cache_hit"] = hit
            return data
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@verification_router.get("/cases/{case_id}/verification/summary", summary="Get verification summary for a case")
def get_verification_summary(case_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_verification_run(session, case_id)
            if run is None:
                return {"investigation_case_id": str(case_id), "has_run": False, "summary": {}, "run": None}
            return {
                "investigation_case_id": str(case_id),
                "has_run": True,
                "run": serialize_verification_run(run),
                "summary": dict(run.summary or {}),
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@verification_router.get("/cases/{case_id}/verification/runs", summary="List verification runs for a case")
def get_verification_runs(case_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            rows = list(
                session.execute(
                    select(VerificationRun).where(VerificationRun.investigation_case_id == case_id).order_by(VerificationRun.created_at.desc())
                ).scalars()
            )
            return [serialize_verification_run(r) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@verification_router.get("/cases/{case_id}/verification/findings", summary="List verified findings with filters")
def get_verification_findings(
    case_id: uuid.UUID,
    settings: Config,
    verdict: Annotated[str | None, Query()] = None,
    review_status: Annotated[str | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_verification_run(session, case_id)
            if run is None:
                return {"items": [], "total": 0, "is_stale": False}
            stmt = select(FindingVerification).where(FindingVerification.verification_run_id == run.id)
            if verdict:
                stmt = stmt.where(FindingVerification.verdict == verdict)
            if review_status:
                stmt = stmt.where(FindingVerification.review_status == review_status)
            rows = list(session.execute(stmt.order_by(FindingVerification.created_at.desc())).scalars())
            if search:
                q = search.strip().lower()
                rows = [r for r in rows if q in r.title.lower() or q in r.rule_id.lower()]
            return {"items": [serialize_finding_verification(r) for r in rows], "total": len(rows), "is_stale": run.is_stale}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@verification_router.get("/cases/{case_id}/verification/findings/{verification_id}", summary="Get single verification record")
def get_verification_detail(case_id: uuid.UUID, verification_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            fv = session.execute(
                select(FindingVerification).where(
                    FindingVerification.id == verification_id,
                    FindingVerification.investigation_case_id == case_id,
                )
            ).scalar_one_or_none()
            if fv is None:
                raise CaseServiceError("Verification record not found.", status_code=404, error_code="VERIFICATION_NOT_FOUND")
            hist = list(
                session.execute(
                    select(VerificationReviewHistory)
                    .where(VerificationReviewHistory.finding_verification_id == fv.id)
                    .order_by(VerificationReviewHistory.created_at.desc())
                ).scalars()
            )
            data = serialize_finding_verification(fv)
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


@verification_router.post("/cases/{case_id}/verification/findings/{verification_id}/review", summary="Record human review on verification verdict")
def post_review_verification(
    case_id: uuid.UUID,
    verification_id: uuid.UUID,
    payload: VerificationReviewIn,
    request: Request,
    settings: Config,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            fv, hist = review_finding_verification(
                session,
                case_id=case_id,
                verification_id=verification_id,
                action=payload.action,
                expected_revision=payload.expected_revision,
                comment=payload.comment,
                reviewer=payload.reviewer,
                request_id=req_id,
            )
            return {
                "verification": serialize_finding_verification(fv),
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


@verification_router.get("/cases/{case_id}/verification/export", summary="Export verification results (JSON or CSV)")
def export_verification(
    case_id: uuid.UUID,
    settings: Config,
    export_format: Annotated[str, Query(alias="format")] = "json",
) -> Response:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = latest_verification_run(session, case_id)
            rows = (
                list(session.execute(select(FindingVerification).where(FindingVerification.verification_run_id == run.id)).scalars())
                if run
                else []
            )
            if export_format.lower() == "csv":
                return Response(
                    content=export_verifications_csv(rows),
                    media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="verification_{case_id}.csv"'},
                )
            payload = {
                "investigation_case_id": str(case_id),
                "run": serialize_verification_run(run) if run else None,
                "verifications": [serialize_finding_verification(r) for r in rows],
            }
            return Response(
                content=json.dumps(payload, indent=2, ensure_ascii=False),
                media_type="application/json; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="verification_{case_id}.json"'},
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc

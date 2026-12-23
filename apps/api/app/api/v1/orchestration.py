"""Phase 5A FastAPI routes for BRAHMA multi-agent orchestration, control, review queue, comparison & export."""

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
from core.db.models.orchestration import (
    OrchestrationEvent,
    OrchestrationRun,
    OrchestrationStageRun,
)
from core.db.orchestration_service import (
    build_review_queue,
    compare_orchestration_runs,
    create_orchestration_run,
    export_orchestration_csv,
    serialize_orch_run,
    serialize_stage_run,
    submit_orchestration_run,
)
from core.db.session import session_scope

orchestration_router = APIRouter(prefix="/api/v1", tags=["orchestration"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="PostgreSQL not configured.")
    return settings.DATABASE_URL


class StartInvestigationIn(BaseModel):
    execution_mode: str = Field(default="standard", max_length=32)
    selected_document_ids: list[str] = Field(default_factory=list)
    force_reprocess: bool = False
    idempotency_key: str | None = Field(default=None, max_length=128)
    run_sync: bool = False


@orchestration_router.post("/cases/{case_id}/investigation/run", summary="Start BRAHMA full investigation workflow")
def post_start_investigation(
    case_id: uuid.UUID,
    payload: StartInvestigationIn,
    request: Request,
    settings: Config,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    req_id = getattr(request.state, "request_id", None)
    try:
        with session_scope(db_url) as session:
            run, reused = create_orchestration_run(
                session,
                case_id=case_id,
                execution_mode=payload.execution_mode,
                selected_document_ids=payload.selected_document_ids or None,
                force_reprocess=payload.force_reprocess,
                idempotency_key=payload.idempotency_key,
                request_id=req_id,
            )
            run_id = run.id
            already_done = reused or run.status in {"COMPLETED", "PARTIAL", "FAILED", "CANCELLED", "BLOCKED"}
            data = serialize_orch_run(run)
            data["idempotent_reuse"] = reused

        if not already_done:
            submit_orchestration_run(run_id, db_url, settings, run_sync=payload.run_sync)
            with session_scope(db_url) as session:
                refreshed = session.get(OrchestrationRun, run_id)
                if refreshed is not None:
                    data = serialize_orch_run(refreshed)
                    data["idempotent_reuse"] = reused
        return data
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.get("/cases/{case_id}/investigation/runs", summary="List BRAHMA investigation runs for a case")
def get_investigation_runs(case_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            rows = list(
                session.execute(
                    select(OrchestrationRun)
                    .where(OrchestrationRun.investigation_case_id == case_id)
                    .order_by(OrchestrationRun.created_at.desc())
                ).scalars()
            )
            return [serialize_orch_run(r) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.get("/cases/{case_id}/investigation/status", summary="Get latest BRAHMA investigation status")
def get_investigation_status(case_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = session.execute(
                select(OrchestrationRun)
                .where(OrchestrationRun.investigation_case_id == case_id)
                .order_by(OrchestrationRun.created_at.desc())
                .limit(1)
            ).scalar_one_or_none()
            if run is None:
                return {"investigation_case_id": str(case_id), "has_run": False, "run": None, "stages": []}
            stages = list(
                session.execute(
                    select(OrchestrationStageRun).where(OrchestrationStageRun.orchestration_run_id == run.id)
                ).scalars()
            )
            return {
                "investigation_case_id": str(case_id),
                "has_run": True,
                "run": serialize_orch_run(run),
                "stages": [serialize_stage_run(st) for st in stages],
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.get("/cases/{case_id}/investigation/runs/{run_id}", summary="Get a BRAHMA investigation run")
def get_investigation_run(case_id: uuid.UUID, run_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(OrchestrationRun, run_id)
            if run is None or run.investigation_case_id != case_id:
                raise CaseServiceError("Orchestration run not found.", status_code=404, error_code="RUN_NOT_FOUND")
            return serialize_orch_run(run)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.get("/cases/{case_id}/investigation/runs/{run_id}/stages", summary="Get stage runs for a BRAHMA run")
def get_investigation_stages(case_id: uuid.UUID, run_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(OrchestrationRun, run_id)
            if run is None or run.investigation_case_id != case_id:
                raise CaseServiceError("Orchestration run not found.", status_code=404, error_code="RUN_NOT_FOUND")
            stages = list(
                session.execute(
                    select(OrchestrationStageRun).where(OrchestrationStageRun.orchestration_run_id == run_id)
                ).scalars()
            )
            return [serialize_stage_run(st) for st in stages]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.get("/cases/{case_id}/investigation/runs/{run_id}/trace", summary="Get execution trace events")
def get_investigation_trace(case_id: uuid.UUID, run_id: uuid.UUID, settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(OrchestrationRun, run_id)
            if run is None or run.investigation_case_id != case_id:
                raise CaseServiceError("Orchestration run not found.", status_code=404, error_code="RUN_NOT_FOUND")
            events = list(
                session.execute(
                    select(OrchestrationEvent)
                    .where(OrchestrationEvent.orchestration_run_id == run_id)
                    .order_by(OrchestrationEvent.created_at.asc())
                ).scalars()
            )
            return [
                {
                    "id": str(e.id),
                    "event_type": e.event_type,
                    "stage_name": e.stage_name,
                    "message": e.message,
                    "detail": dict(e.detail or {}),
                    "created_at": e.created_at.isoformat(),
                }
                for e in events
            ]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.get("/cases/{case_id}/investigation/runs/{run_id}/results", summary="Get assembled results summary")
def get_investigation_results(case_id: uuid.UUID, run_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(OrchestrationRun, run_id)
            if run is None or run.investigation_case_id != case_id:
                raise CaseServiceError("Orchestration run not found.", status_code=404, error_code="RUN_NOT_FOUND")
            return {
                "run_id": str(run.id),
                "status": run.status,
                "execution_mode": run.execution_mode,
                "result_summary": dict(run.result_summary or {}),
                "stage_timings_ms": dict(run.stage_timings_ms or {}),
                "warnings": list(run.warnings or []),
                "errors": list(run.errors or []),
                "aws_cost_usd": str(run.aws_cost_usd),
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.post("/cases/{case_id}/investigation/runs/{run_id}/pause", summary="Request safe pause at next boundary")
def post_pause_investigation(case_id: uuid.UUID, run_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(OrchestrationRun, run_id)
            if run is None or run.investigation_case_id != case_id:
                raise CaseServiceError("Orchestration run not found.", status_code=404, error_code="RUN_NOT_FOUND")
            run.pause_requested = True
            if run.status in {"QUEUED", "RUNNING"}:
                run.status = "PAUSED"
            return serialize_orch_run(run)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.post("/cases/{case_id}/investigation/runs/{run_id}/cancel", summary="Request cancellation at next safe boundary")
def post_cancel_investigation(case_id: uuid.UUID, run_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(OrchestrationRun, run_id)
            if run is None or run.investigation_case_id != case_id:
                raise CaseServiceError("Orchestration run not found.", status_code=404, error_code="RUN_NOT_FOUND")
            run.cancel_requested = True
            if run.status in {"QUEUED", "RUNNING", "PAUSED"}:
                run.status = "CANCELLED"
            return serialize_orch_run(run)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.post("/cases/{case_id}/investigation/runs/{run_id}/resume", summary="Resume a paused run")
def post_resume_investigation(case_id: uuid.UUID, run_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            run = session.get(OrchestrationRun, run_id)
            if run is None or run.investigation_case_id != case_id:
                raise CaseServiceError("Orchestration run not found.", status_code=404, error_code="RUN_NOT_FOUND")
            run.pause_requested = False
            run.status = "QUEUED"
            mode = run.execution_mode
        submit_orchestration_run(run_id, db_url, settings, run_sync=False)
        return {"run_id": str(run_id), "status": "QUEUED", "execution_mode": mode}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.post("/cases/{case_id}/investigation/runs/{run_id}/retry", summary="Retry failed/incremental run")
def post_retry_investigation(case_id: uuid.UUID, run_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            prev = session.get(OrchestrationRun, run_id)
            if prev is None or prev.investigation_case_id != case_id:
                raise CaseServiceError("Orchestration run not found.", status_code=404, error_code="RUN_NOT_FOUND")
            new_run, _ = create_orchestration_run(
                session,
                case_id=case_id,
                execution_mode="incremental",
                force_reprocess=True,
            )
            new_id = new_run.id
        submit_orchestration_run(new_id, db_url, settings, run_sync=False)
        return {"new_run_id": str(new_id), "status": "QUEUED"}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.get("/cases/{case_id}/investigation/review-queue", summary="Unified human review queue")
def get_investigation_review_queue(
    case_id: uuid.UUID,
    settings: Config,
    agent: Annotated[str | None, Query()] = None,
    priority: Annotated[str | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            items = build_review_queue(session, case_id=case_id, agent=agent, priority=priority, status_filter=status_filter)
            return {"items": items, "total": len(items)}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.get("/cases/{case_id}/investigation/comparison", summary="Compare two BRAHMA investigation runs")
def get_investigation_comparison(
    case_id: uuid.UUID,
    settings: Config,
    run_a: Annotated[uuid.UUID, Query()],
    run_b: Annotated[uuid.UUID, Query()],
) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            a = session.get(OrchestrationRun, run_a)
            b = session.get(OrchestrationRun, run_b)
            if not a or not b or a.investigation_case_id != case_id or b.investigation_case_id != case_id:
                raise CaseServiceError("Run not found for comparison.", status_code=404, error_code="RUN_NOT_FOUND")
            return compare_orchestration_runs(a, b)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@orchestration_router.get("/cases/{case_id}/investigation/export", summary="Export latest BRAHMA run (JSON or CSV)")
def export_investigation(
    case_id: uuid.UUID,
    settings: Config,
    export_format: Annotated[str, Query(alias="format")] = "json",
) -> Response:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as session:
            if session.get(InvestigationCase, case_id) is None:
                raise CaseServiceError("Case not found.", status_code=404, error_code="CASE_NOT_FOUND")
            run = session.execute(
                select(OrchestrationRun)
                .where(OrchestrationRun.investigation_case_id == case_id)
                .order_by(OrchestrationRun.created_at.desc())
                .limit(1)
            ).scalar_one_or_none()
            stages = (
                list(
                    session.execute(
                        select(OrchestrationStageRun).where(OrchestrationStageRun.orchestration_run_id == run.id)
                    ).scalars()
                )
                if run
                else []
            )
            if export_format.lower() == "csv":
                return Response(
                    content=export_orchestration_csv(stages),
                    media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="brahma_{case_id}.csv"'},
                )
            payload = {
                "investigation_case_id": str(case_id),
                "run": serialize_orch_run(run) if run else None,
                "stages": [serialize_stage_run(st) for st in stages],
            }
            return Response(
                content=json.dumps(payload, indent=2, ensure_ascii=False),
                media_type="application/json; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="brahma_{case_id}.json"'},
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc

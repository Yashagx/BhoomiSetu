"""FastAPI routes for Comparative Benchmarking, Multi-Agent Ablation & Experiment Management."""

from __future__ import annotations

import csv
import io
import json
import uuid
from typing import Annotated, Any

from app.api.v1.cases import _handle_service_exc
from app.configuration.dependencies import get_settings
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from core.configuration.settings import Settings
from core.db.case_service import CaseServiceError
from core.db.experiment_service import (
    cancel_experiment,
    create_and_start_experiment,
    get_comparison_payload,
    get_errors_payload,
    load_ocr_docs_by_case,
    resume_experiment,
    serialize_experiment_run,
)
from core.db.models.experiment import ExperimentResult, ExperimentRun
from core.db.session import session_scope
from eval.experiments import ABLATION_REGISTRY, METHOD_REGISTRY, build_agent_contributions
from eval.experiments.adapters import check_llamacpp_available
from eval.experiments.contracts import ExperimentMethodResult

experiments_router = APIRouter(prefix="/api/v1/research/experiments", tags=["research_experiments"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="PostgreSQL not configured.")
    return settings.DATABASE_URL


class RunExperimentIn(BaseModel):
    name: str = "Comparative Benchmark"
    method_ids: list[str] = Field(default_factory=lambda: ["M1", "M4", "M5", "M6", "M7", "M8"])
    ablation_ids: list[str] = Field(default_factory=list)
    eligible_cases: list[str] | None = None
    document_ids: list[str] | None = None
    execution_mode: str = "deterministic_only"
    cache_policy: str = "use_cache"
    reference_release: str | None = None
    run_async: bool = True


@experiments_router.get("/methods", summary="List registered comparative methods and ablations")
def list_methods() -> dict[str, Any]:
    llm_ok = check_llamacpp_available()
    docs_by_case, _ = load_ocr_docs_by_case()
    return {
        "methods": [m.model_dump() for m in METHOD_REGISTRY.values()],
        "ablations": [a.model_dump() for a in ABLATION_REGISTRY.values()],
        "local_llm_available": llm_ok,
        "available_cases": sorted(docs_by_case.keys()),
        "available_documents": sum(len(v) for v in docs_by_case.values()),
    }


@experiments_router.get("/configurations", summary="List preset reproducible configurations")
def list_configurations() -> list[dict[str, Any]]:
    return [
        {
            "id": "deterministic_progression",
            "name": "Deterministic Progression (M1, M4–M8)",
            "method_ids": ["M1", "M4", "M5", "M6", "M7", "M8"],
            "ablation_ids": [],
            "execution_mode": "deterministic_only",
            "cache_policy": "use_cache",
        },
        {
            "id": "full_ablation_suite",
            "name": "Agent Ablation Suite (M8 + A1–A8)",
            "method_ids": ["M8"],
            "ablation_ids": ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"],
            "execution_mode": "deterministic_only",
            "cache_policy": "use_cache",
        },
        {
            "id": "local_llm_pilot",
            "name": "Local LLM Pilot (M2, M3 — 5 State Docs)",
            "method_ids": ["M2", "M3"],
            "ablation_ids": [],
            "execution_mode": "hybrid_with_local_llm",
            "cache_policy": "fresh_no_cache",
        },
    ]


@experiments_router.post("/run", summary="Start a bounded comparative or ablation experiment run")
def post_run_experiment(payload: RunExperimentIn, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        return create_and_start_experiment(
            db_url,
            name=payload.name,
            method_ids=payload.method_ids,
            ablation_ids=payload.ablation_ids,
            eligible_cases=payload.eligible_cases,
            document_ids=payload.document_ids,
            execution_mode=payload.execution_mode,
            cache_policy=payload.cache_policy,
            reference_release=payload.reference_release,
            run_async=payload.run_async,
        )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@experiments_router.get("/runs", summary="List historical experiment runs")
def list_runs(settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            rows = list(s.execute(select(ExperimentRun).order_by(ExperimentRun.created_at.desc())).scalars())
            return [serialize_experiment_run(r) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@experiments_router.get("/runs/{run_id}", summary="Get experiment run detail with per-method results")
def get_run(run_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            run = s.get(ExperimentRun, run_id)
            if run is None:
                raise CaseServiceError("Experiment run not found.", status_code=404, error_code="EXP_NOT_FOUND")
            results = list(s.execute(select(ExperimentResult).where(ExperimentResult.run_id == run_id).order_by(ExperimentResult.created_at)).scalars())
            return serialize_experiment_run(run, results)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@experiments_router.get("/runs/{run_id}/progress", summary="Poll experiment run progress")
def get_run_progress(run_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            run = s.get(ExperimentRun, run_id)
            if run is None:
                raise CaseServiceError("Experiment run not found.", status_code=404, error_code="EXP_NOT_FOUND")
            return {
                "id": str(run.id),
                "status": run.status,
                "progress": dict(run.progress or {}),
                "completed_methods": list(run.completed_methods or []),
                "cancel_requested": run.cancel_requested,
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@experiments_router.post("/runs/{run_id}/cancel", summary="Cancel an active or pending experiment run")
def post_cancel_run(run_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        res = cancel_experiment(db_url, run_id)
        if res is None:
            raise CaseServiceError("Experiment run not found.", status_code=404, error_code="EXP_NOT_FOUND")
        return res
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@experiments_router.post("/runs/{run_id}/resume", summary="Resume a cancelled, partial, or failed experiment run")
def post_resume_run(run_id: uuid.UUID, settings: Config, run_async: bool = True) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        res = resume_experiment(db_url, run_id, run_async=run_async)
        if res is None:
            raise CaseServiceError("Experiment run not found.", status_code=404, error_code="EXP_NOT_FOUND")
        return res
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@experiments_router.get("/compare", summary="Paired comparison between two methods in a run")
def get_compare(run_id: uuid.UUID, method_a: str, method_b: str, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        comp = get_comparison_payload(db_url, run_id, method_a, method_b)
        if comp is None:
            raise CaseServiceError("Requested methods not found in run.", status_code=404, error_code="EXP_COMPARE_NOT_FOUND")
        return comp
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@experiments_router.get("/ablation", summary="List ablation results for latest or selected run")
def get_ablation(settings: Config, run_id: uuid.UUID | None = None) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            stmt = select(ExperimentResult).where(ExperimentResult.is_ablation.is_(True))
            if run_id is not None:
                stmt = stmt.where(ExperimentResult.run_id == run_id)
            rows = list(s.execute(stmt.order_by(ExperimentResult.created_at.desc())).scalars())
            return {
                "count": len(rows),
                "ablations": [
                    {
                        "run_id": str(r.run_id),
                        "ablation_id": r.method_id,
                        "name": r.method_name,
                        "removed_component": r.removed_component,
                        "status": r.status,
                        "latency_ms": r.latency_ms,
                        "metrics": (r.payload or {}).get("metrics", {}),
                        "limitations": (r.payload or {}).get("limitations", []),
                    }
                    for r in rows
                ],
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@experiments_router.get("/contributions", summary="List recorded agent contributions")
def get_contributions(settings: Config, run_id: uuid.UUID | None = None) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            if run_id is None:
                latest = s.execute(select(ExperimentRun).order_by(ExperimentRun.created_at.desc()).limit(1)).scalar_one_or_none()
                if latest is None:
                    return {"run_id": None, "count": 0, "contributions": []}
                run_id = latest.id
            rows = list(s.execute(select(ExperimentResult).where(ExperimentResult.run_id == run_id)).scalars())
            parsed = [ExperimentMethodResult.model_validate(r.payload) for r in rows if r.payload]
            contribs = build_agent_contributions(parsed)
            return {"run_id": str(run_id), "count": len(contribs), "contributions": [c.model_dump() for c in contribs]}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@experiments_router.get("/errors", summary="Error taxonomy breakdown across experiment run")
def get_errors(settings: Config, run_id: uuid.UUID | None = None) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        return get_errors_payload(db_url, run_id)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@experiments_router.get("/export", summary="Export experiment run results as JSON or CSV")
def export_experiment(settings: Config, run_id: uuid.UUID | None = None, fmt: str = "json") -> Response:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            run = (
                s.get(ExperimentRun, run_id)
                if run_id is not None
                else s.execute(select(ExperimentRun).order_by(ExperimentRun.created_at.desc()).limit(1)).scalar_one_or_none()
            )
            if run is None:
                raise CaseServiceError("No experiment run available to export.", status_code=404, error_code="EXP_NOT_FOUND")
            results = list(s.execute(select(ExperimentResult).where(ExperimentResult.run_id == run.id)).scalars())
            if fmt.lower() == "csv":
                buf = io.StringIO()
                writer = csv.writer(buf)
                writer.writerow(["method_id", "method_name", "is_ablation", "removed_component", "status", "input_documents", "processed_documents", "latency_ms", "reference_metrics_status"])
                for r in results:
                    writer.writerow([r.method_id, r.method_name, r.is_ablation, r.removed_component or "", r.status, r.input_documents, r.processed_documents, r.latency_ms, r.reference_metrics_status])
                return Response(
                    content=buf.getvalue(),
                    media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{run.experiment_code}.csv"'},
                )
            payload = serialize_experiment_run(run, results)
            return Response(
                content=json.dumps(payload, indent=2, ensure_ascii=False),
                media_type="application/json; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{run.experiment_code}.json"'},
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc

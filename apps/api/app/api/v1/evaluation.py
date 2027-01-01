"""Phase 6A.3 FastAPI routes for Research Evaluation Engine & Performance Analytics."""

from __future__ import annotations

import json
import uuid
from typing import Annotated, Any

from app.api.v1.cases import _handle_service_exc
from app.configuration.dependencies import get_settings
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import select

from core.configuration.settings import Settings
from core.db.case_service import CaseServiceError
from core.db.models.annotation import GroundTruthRelease
from core.db.models.evaluation import EvaluationRun
from core.db.session import session_scope
from eval.metrics import run_controlled_metric_validation, score_release_against_predictions

evaluation_router = APIRouter(prefix="/api/v1/research/evaluation", tags=["research_evaluation"])
Config = Annotated[Settings, Depends(get_settings)]


def _require_db(settings: Settings) -> str:
    if not settings.DATABASE_URL:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="PostgreSQL not configured.")
    return settings.DATABASE_URL


def _serialize_eval(r: EvaluationRun) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "run_kind": r.run_kind,
        "status": r.status,
        "ground_truth_version": r.ground_truth_version,
        "configuration": dict(r.configuration or {}),
        "summary": dict(r.summary or {}),
        "metrics": dict(r.metrics or {}),
        "limitations": r.limitations,
        "created_at": r.created_at.isoformat(),
    }


class RunEvaluationIn(BaseModel):
    run_kind: str = "CONTROLLED_DIAGNOSTIC"
    ground_truth_version: str | None = None
    prediction_snapshot: dict[str, Any] | None = None
    allow_test_release: bool = False


@evaluation_router.get("/readiness", summary="Check real ground-truth evaluation readiness")
def get_readiness(settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            releases = list(s.execute(select(GroundTruthRelease).where(GroundTruthRelease.is_test_only.is_(False))).scalars())
            ready = len(releases) > 0
            return {
                "ready_for_real_evaluation": ready,
                "status": "READY" if ready else "AWAITING_REFERENCE_DATA",
                "frozen_releases": [r.version_tag for r in releases],
                "controlled_diagnostic_available": True,
                "dataset_partition": "exposed_development_diagnostic",
                "note": "Real P/R/F1/CER/WER scores require at least one frozen human-reviewed ground-truth release." if not ready else "Frozen reference release available for scoring.",
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@evaluation_router.post("/run", summary="Execute evaluation run (controlled diagnostic or real GT)")
def post_run_evaluation(payload: RunEvaluationIn, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            if payload.run_kind == "REAL_GROUND_TRUTH":
                stmt = select(GroundTruthRelease).where(
                    GroundTruthRelease.version_tag == (payload.ground_truth_version or ""),
                )
                if not payload.allow_test_release:
                    stmt = stmt.where(GroundTruthRelease.is_test_only.is_(False))
                rel = s.execute(stmt).scalar_one_or_none()
                if rel is None:
                    ev = EvaluationRun(
                        run_kind="REAL_GROUND_TRUTH",
                        status="AWAITING_REFERENCE_DATA",
                        ground_truth_version=payload.ground_truth_version,
                        configuration={"requested_kind": payload.run_kind},
                        summary={"reason": "No frozen ground-truth release matched the request."},
                        metrics={},
                        limitations="Genuine human reference labels are required before computing real-world accuracy.",
                    )
                    s.add(ev)
                    s.flush()
                    return _serialize_eval(ev)
                if not payload.prediction_snapshot:
                    ev = EvaluationRun(
                        run_kind="REAL_GROUND_TRUTH",
                        status="AWAITING_REFERENCE_DATA",
                        ground_truth_version=rel.version_tag,
                        configuration={"requested_kind": payload.run_kind, "is_test_only": rel.is_test_only},
                        summary={"reason": "A frozen prediction snapshot is required to score this release."},
                        metrics={},
                        limitations="Provide prediction_snapshot to execute real reference scoring.",
                    )
                    s.add(ev)
                    s.flush()
                    return _serialize_eval(ev)
                scored = score_release_against_predictions(dict(rel.snapshot or {}), payload.prediction_snapshot)
                ev = EvaluationRun(
                    run_kind="REAL_GROUND_TRUTH",
                    status=scored["status"],
                    ground_truth_version=rel.version_tag,
                    configuration={
                        "suite": "real_release_scoring",
                        "is_test_only": rel.is_test_only,
                        "release_checksum": rel.checksum_sha256,
                    },
                    summary={
                        "evaluated_documents": scored["evaluated_documents"],
                        "error_count": len(scored["errors"]),
                    },
                    metrics=scored,
                    limitations=(
                        "Isolated test-only release scoring; NOT real-world land-record accuracy."
                        if rel.is_test_only
                        else "Computed against frozen reference release; dataset partition limitations still apply."
                    ),
                )
                s.add(ev)
                s.flush()
                return _serialize_eval(ev)

            # Controlled mathematical validation suite (clearly separated from real GT!)
            val = run_controlled_metric_validation()
            ev = EvaluationRun(
                run_kind="CONTROLLED_DIAGNOSTIC",
                status="COMPLETED",
                ground_truth_version=None,
                configuration={"suite": "controlled_synthetic_metric_validation"},
                summary={"total_checks": val["total_checks"], "passed": val["passed"], "failed": val["failed"]},
                metrics=val,
                limitations="Controlled synthetic fixtures verify formula correctness only; they do NOT represent real-world land-record accuracy.",
            )
            s.add(ev)
            s.flush()
            return _serialize_eval(ev)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@evaluation_router.get("/runs", summary="List historical evaluation runs")
def list_evaluation_runs(settings: Config) -> list[dict[str, Any]]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            rows = list(s.execute(select(EvaluationRun).order_by(EvaluationRun.created_at.desc())).scalars())
            return [_serialize_eval(r) for r in rows]
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@evaluation_router.get("/summary", summary="Get latest evaluation summary")
def get_evaluation_summary(settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            latest = s.execute(select(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(1)).scalar_one_or_none()
            return {"has_run": latest is not None, "latest": _serialize_eval(latest) if latest else None}
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@evaluation_router.get("/runs/{run_id}", summary="Get single evaluation run detail")
def get_evaluation_run(run_id: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            row = s.get(EvaluationRun, run_id)
            if row is None:
                raise CaseServiceError("Evaluation run not found.", status_code=404, error_code="EVAL_NOT_FOUND")
            return _serialize_eval(row)
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@evaluation_router.get("/compare", summary="Compare two historical evaluation runs")
def compare_evaluation_runs(run_a: uuid.UUID, run_b: uuid.UUID, settings: Config) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            a = s.get(EvaluationRun, run_a)
            b = s.get(EvaluationRun, run_b)
            if a is None or b is None:
                raise CaseServiceError("One or both evaluation runs not found.", status_code=404, error_code="EVAL_NOT_FOUND")
            comparable = (a.run_kind == b.run_kind) and (a.ground_truth_version == b.ground_truth_version)
            return {
                "comparable": comparable,
                "reason": None if comparable else "Runs differ in run_kind or ground_truth_version.",
                "run_a": _serialize_eval(a),
                "run_b": _serialize_eval(b),
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@evaluation_router.get("/errors", summary="List recorded evaluation errors from latest or selected run")
def get_evaluation_errors(settings: Config, run_id: uuid.UUID | None = None) -> dict[str, Any]:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            row = (
                s.get(EvaluationRun, run_id)
                if run_id is not None
                else s.execute(select(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(1)).scalar_one_or_none()
            )
            if row is None:
                return {"run_id": None, "status": "AWAITING_REFERENCE_DATA", "errors": []}
            return {
                "run_id": str(row.id),
                "status": row.status,
                "errors": list((row.metrics or {}).get("errors") or []),
            }
    except Exception as exc:
        raise _handle_service_exc(exc) from exc


@evaluation_router.get("/export", summary="Export latest evaluation run JSON")
def export_evaluation(settings: Config) -> Response:
    db_url = _require_db(settings)
    try:
        with session_scope(db_url) as s:
            latest = s.execute(select(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(1)).scalar_one_or_none()
            payload = _serialize_eval(latest) if latest else {"status": "AWAITING_REFERENCE_DATA"}
            return Response(
                content=json.dumps(payload, indent=2, ensure_ascii=False),
                media_type="application/json; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="evaluation_latest.json"'},
            )
    except Exception as exc:
        raise _handle_service_exc(exc) from exc

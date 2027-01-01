"""Phase 6A.4 persistent Experiment Management service (bounded single-worker execution)."""

from __future__ import annotations

import json
import os
import threading
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.db.models.experiment import ExperimentResult, ExperimentRun
from core.db.session import session_scope
from eval.experiments import (
    ABLATION_REGISTRY,
    METHOD_REGISTRY,
    ExperimentMethodResult,
    ExperimentRunner,
    build_agent_contributions,
    build_experiment_configuration,
    compare_method_results,
    compute_descriptive_stats,
    summarize_errors,
)
from eval.experiments.contracts import ErrorRecord

REPO_ROOT = Path(__file__).resolve().parents[2]
OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"


def _resolve_ocr_dir() -> Path:
    env_root = os.environ.get("DATASET_ROOT", "").strip()
    if env_root:
        cand = Path(env_root) / "datasets" / "processed" / "ocr_phase3a"
        if cand.is_dir():
            return cand
    return OCR_DIR

_ACTIVE_RUNNERS: dict[str, ExperimentRunner] = {}
_RUNNER_LOCK = threading.Lock()


def _utcnow() -> datetime:
    return datetime.now(UTC)


def load_ocr_docs_by_case(selected_cases: list[str] | None = None, selected_docs: list[str] | None = None) -> tuple[dict[str, list[dict[str, Any]]], dict[str, str]]:
    by_case: dict[str, list[dict[str, Any]]] = defaultdict(list)
    doc_texts: dict[str, str] = {}
    ocr_dir = _resolve_ocr_dir()
    if not ocr_dir.is_dir():
        return {}, {}
    case_set = {c.lower() for c in selected_cases} if selected_cases else None
    doc_set = set(selected_docs) if selected_docs else None
    for fpath in sorted(ocr_dir.glob("DOC-*.json")):
        doc_id = fpath.stem
        if doc_set and doc_id not in doc_set:
            continue
        data = json.loads(fpath.read_text(encoding="utf-8"))
        state = str(data.get("state") or "Unknown")
        if case_set and state.lower() not in case_set:
            continue
        raw_text = str(data.get("raw_text") or "")
        words = [
            {
                "word_identifier": f"p1-w{i + 1}",
                "text": tok,
                "confidence": None,
                "block_number": 1,
                "paragraph_number": 1,
                "line_number": (i // 8) + 1,
            }
            for i, tok in enumerate(raw_text.split())
        ]
        by_case[state].append({
            "document_id": doc_id,
            "state": state,
            "languages": str(data.get("languages") or "eng").split("+"),
            "pages": [{"page_number": 1, "raw_text": raw_text, "text": raw_text, "words": words}],
        })
        doc_texts[doc_id] = raw_text
    return dict(by_case), doc_texts


def serialize_experiment_run(run: ExperimentRun, results: list[ExperimentResult] | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": str(run.id),
        "experiment_code": run.experiment_code,
        "name": run.name,
        "status": run.status,
        "execution_mode": run.execution_mode,
        "cache_policy": run.cache_policy,
        "reference_release": run.reference_release,
        "is_controlled_fixture": run.is_controlled_fixture,
        "configuration": dict(run.configuration or {}),
        "progress": dict(run.progress or {}),
        "summary": dict(run.summary or {}),
        "completed_methods": list(run.completed_methods or []),
        "config_hash": run.config_hash,
        "cancel_requested": run.cancel_requested,
        "error_message": run.error_message,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "created_at": run.created_at.isoformat(),
    }
    if results is not None:
        out["results"] = [serialize_experiment_result(r) for r in results]
    return out


def serialize_experiment_result(r: ExperimentResult) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "run_id": str(r.run_id),
        "method_id": r.method_id,
        "method_name": r.method_name,
        "is_ablation": r.is_ablation,
        "removed_component": r.removed_component,
        "status": r.status,
        "input_documents": r.input_documents,
        "processed_documents": r.processed_documents,
        "failed_documents": r.failed_documents,
        "cases_covered": r.cases_covered,
        "input_coverage_ratio": r.input_coverage_ratio,
        "latency_ms": r.latency_ms,
        "reference_metrics_status": r.reference_metrics_status,
        "payload": dict(r.payload or {}),
        "created_at": r.created_at.isoformat(),
    }


def _persist_single_result(s: Session, run: ExperimentRun, res: ExperimentMethodResult) -> None:
    s.add(
        ExperimentResult(
            run_id=run.id,
            method_id=res.method_id,
            method_name=res.method_name,
            is_ablation=res.is_ablation,
            removed_component=res.removed_component,
            status=res.status,
            input_documents=res.input_documents,
            processed_documents=res.processed_documents,
            failed_documents=res.failed_documents,
            cases_covered=res.cases_covered,
            input_coverage_ratio=res.input_coverage_ratio,
            latency_ms=res.latency_ms,
            reference_metrics_status=res.reference_metrics_status,
            payload=res.model_dump(),
        )
    )
    done = list(run.completed_methods or [])
    if res.method_id not in done:
        done.append(res.method_id)
    run.completed_methods = done
    total_target = int((run.progress or {}).get("total_methods") or len(done))
    run.progress = {
        "total_methods": total_target,
        "completed_methods": len(done),
        "last_method": res.method_id,
        "percent": round(100.0 * len(done) / max(1, total_target), 1),
    }


def _execute_run_worker(db_url: str, run_id: uuid.UUID, resume: bool = False) -> None:
    runner = ExperimentRunner()
    key = str(run_id)
    with _RUNNER_LOCK:
        _ACTIVE_RUNNERS[key] = runner

    try:
        with session_scope(db_url) as s:
            run = s.get(ExperimentRun, run_id)
            if run is None:
                return
            cfg = dict(run.configuration or {})
            method_ids = list(cfg.get("method_ids") or [])
            ablation_ids = list(cfg.get("ablation_ids") or [])
            selected_cases = list(cfg.get("eligible_cases") or []) or None
            selected_docs = list(cfg.get("document_ids") or []) or None
            already_done = set(run.completed_methods or []) if resume else set()
            use_cache = run.cache_policy == "use_cache"
            run.status = "RUNNING"
            run.started_at = run.started_at or _utcnow()
            run.cancel_requested = False

        docs_by_case, _ = load_ocr_docs_by_case(selected_cases=selected_cases, selected_docs=selected_docs)

        def _on_progress(_mid: str, res: ExperimentMethodResult) -> None:
            with session_scope(db_url) as s:
                r = s.get(ExperimentRun, run_id)
                if r is None:
                    return
                _persist_single_result(s, r, res)
                if r.cancel_requested:
                    runner.request_cancel()

        results, cancelled = runner.run_methods(
            docs_by_case=docs_by_case,
            method_ids=method_ids,
            ablation_ids=ablation_ids,
            use_cache=use_cache,
            already_completed=already_done,
            on_progress=_on_progress,
        )

        with session_scope(db_url) as s:
            r = s.get(ExperimentRun, run_id)
            if r is None:
                return
            all_rows = list(s.execute(select(ExperimentResult).where(ExperimentResult.run_id == run_id)).scalars())
            parsed = [ExperimentMethodResult.model_validate(row.payload) for row in all_rows if row.payload]
            all_errs = [e for pr in parsed for e in pr.errors]
            latencies = [pr.latency_ms for pr in parsed]
            r.summary = {
                "methods_completed": len(parsed),
                "total_latency_ms": round(sum(latencies), 2),
                "latency_stats": compute_descriptive_stats(latencies),
                "error_summary": summarize_errors(all_errs),
                "contribution_count": len(build_agent_contributions(parsed)),
                "reference_metrics_status": "AWAITING_REFERENCE_DATA",
            }
            r.completed_at = _utcnow()
            if cancelled or r.cancel_requested:
                r.status = "CANCELLED"
            elif any(res.status == "FAILED" for res in results):
                r.status = "PARTIAL" if any(res.status == "COMPLETED" for res in results) else "FAILED"
            else:
                r.status = "COMPLETED"
    except Exception as exc:  # noqa: BLE001 — worker boundary persists failure state cleanly
        with session_scope(db_url) as s:
            r = s.get(ExperimentRun, run_id)
            if r is not None:
                r.status = "FAILED"
                r.error_message = f"{exc.__class__.__name__}: {exc}"
                r.completed_at = _utcnow()
    finally:
        with _RUNNER_LOCK:
            _ACTIVE_RUNNERS.pop(key, None)


def create_and_start_experiment(
    db_url: str,
    *,
    name: str,
    method_ids: list[str],
    ablation_ids: list[str] | None = None,
    eligible_cases: list[str] | None = None,
    document_ids: list[str] | None = None,
    execution_mode: str = "deterministic_only",
    cache_policy: str = "use_cache",
    reference_release: str | None = None,
    run_async: bool = True,
) -> dict[str, Any]:
    docs_by_case, doc_texts = load_ocr_docs_by_case(selected_cases=eligible_cases, selected_docs=document_ids)
    valid_methods = [m.upper() for m in method_ids if m.upper() in METHOD_REGISTRY]
    valid_ablations = [a.upper() for a in (ablation_ids or []) if a.upper() in ABLATION_REGISTRY]
    cfg = build_experiment_configuration(
        method_ids=valid_methods,
        ablation_ids=valid_ablations,
        eligible_cases=list(docs_by_case.keys()),
        doc_texts=doc_texts,
        execution_mode=execution_mode,
        cache_policy=cache_policy,
        reference_release=reference_release,
    )
    code = f"EXP-{uuid.uuid4().hex[:8].upper()}"
    total_methods = len(valid_methods) + len(valid_ablations)
    with session_scope(db_url) as s:
        run = ExperimentRun(
            experiment_code=code,
            name=name.strip() or f"Benchmark {code}",
            status="PENDING",
            execution_mode=execution_mode,
            cache_policy=cache_policy,
            reference_release=reference_release,
            configuration=cfg.model_dump(),
            progress={"total_methods": total_methods, "completed_methods": 0, "last_method": None, "percent": 0.0},
            summary={},
            completed_methods=[],
            config_hash=cfg.config_hash,
        )
        s.add(run)
        s.flush()
        run_id = run.id
        snap = serialize_experiment_run(run)

    if run_async:
        t = threading.Thread(target=_execute_run_worker, args=(db_url, run_id, False), daemon=True)
        t.start()
    else:
        _execute_run_worker(db_url, run_id, False)
        with session_scope(db_url) as s:
            r = s.get(ExperimentRun, run_id)
            res_rows = list(s.execute(select(ExperimentResult).where(ExperimentResult.run_id == run_id)).scalars())
            return serialize_experiment_run(r, res_rows) if r else snap
    return snap


def cancel_experiment(db_url: str, run_id: uuid.UUID) -> dict[str, Any] | None:
    with session_scope(db_url) as s:
        run = s.get(ExperimentRun, run_id)
        if run is None:
            return None
        run.cancel_requested = True
        if run.status in {"PENDING", "RUNNING"}:
            run.status = "CANCELLED"
            run.completed_at = _utcnow()
        snap = serialize_experiment_run(run)
    with _RUNNER_LOCK:
        active = _ACTIVE_RUNNERS.get(str(run_id))
        if active is not None:
            active.request_cancel()
    return snap


def resume_experiment(db_url: str, run_id: uuid.UUID, *, run_async: bool = True) -> dict[str, Any] | None:
    with session_scope(db_url) as s:
        run = s.get(ExperimentRun, run_id)
        if run is None:
            return None
        if run.status not in {"CANCELLED", "PARTIAL", "FAILED"}:
            return serialize_experiment_run(run)
        run.status = "PENDING"
        run.cancel_requested = False
        snap = serialize_experiment_run(run)
    if run_async:
        t = threading.Thread(target=_execute_run_worker, args=(db_url, run_id, True), daemon=True)
        t.start()
    else:
        _execute_run_worker(db_url, run_id, True)
        with session_scope(db_url) as s:
            r = s.get(ExperimentRun, run_id)
            res_rows = list(s.execute(select(ExperimentResult).where(ExperimentResult.run_id == run_id)).scalars())
            return serialize_experiment_run(r, res_rows) if r else snap
    return snap


def get_comparison_payload(db_url: str, run_id: uuid.UUID, method_a: str, method_b: str) -> dict[str, Any] | None:
    with session_scope(db_url) as s:
        rows = list(s.execute(select(ExperimentResult).where(ExperimentResult.run_id == run_id)).scalars())
        by_id = {r.method_id.upper(): ExperimentMethodResult.model_validate(r.payload) for r in rows if r.payload}
        a = by_id.get(method_a.upper())
        b = by_id.get(method_b.upper())
        if a is None or b is None:
            return None
        return compare_method_results(a, b)


def get_errors_payload(db_url: str, run_id: uuid.UUID | None = None) -> dict[str, Any]:
    with session_scope(db_url) as s:
        if run_id is None:
            latest = s.execute(select(ExperimentRun).order_by(ExperimentRun.created_at.desc()).limit(1)).scalar_one_or_none()
            if latest is None:
                return {"run_id": None, "summary": summarize_errors([]), "errors": []}
            run_id = latest.id
        rows = list(s.execute(select(ExperimentResult).where(ExperimentResult.run_id == run_id)).scalars())
        errs: list[ErrorRecord] = []
        for row in rows:
            pr = ExperimentMethodResult.model_validate(row.payload)
            errs.extend(pr.errors)
        return {"run_id": str(run_id), "summary": summarize_errors(errs), "errors": [e.model_dump() for e in errs]}

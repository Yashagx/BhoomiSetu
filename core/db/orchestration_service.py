"""Phase 5A BRAHMA orchestration service — durable checkpoints, single-flight execution, recovery & review queue."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from adapters.providers.storage.local import LocalStorageProvider
from core.brahma.contracts import (
    BRAHMA_VERSION,
    STAGE_METADATA,
    STAGE_ORDER,
    compute_stage_fingerprint,
)
from core.brahma.graph import NodeHandlers, execute_brahma_workflow
from core.brahma.state import BrahmaState
from core.configuration.settings import Settings
from core.db.case_service import CaseServiceError, record_audit_event
from core.db.discrepancy_service import latest_reasoning_run, run_case_reasoning
from core.db.entity_service import latest_entity_run, resolve_case_entities
from core.db.graph_service import load_case_knowledge_graph
from core.db.intelligence_service import run_document_intelligence
from core.db.models.discrepancy import DiscrepancyFinding
from core.db.models.entity_intelligence import EntityCandidateMatchModel
from core.db.models.intelligence import DocumentIntelligenceField, DocumentIntelligenceRun
from core.db.models.investigation import Document, DocumentVersion, InvestigationCase
from core.db.models.orchestration import (
    OrchestrationCheckpoint,
    OrchestrationEvent,
    OrchestrationRun,
    OrchestrationStageRun,
)
from core.db.models.temporal import TemporalEvent
from core.db.ocr_service import get_recommended_language, start_document_ocr
from core.db.session import session_scope
from core.db.report_service import generate_case_report
from core.db.temporal_service import latest_temporal_run, run_case_temporal_analysis
from core.db.verification_service import run_case_verification
from knowledge.graph.contracts import csv_safe

# Single worker for low-memory laptop safety (prevents concurrent OCR/LLM spikes)
_BRAHMA_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="brahma")
_LOCK = threading.Lock()


def _utcnow() -> datetime:
    return datetime.now(UTC)


def serialize_orch_run(run: OrchestrationRun) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "investigation_case_id": str(run.investigation_case_id),
        "workflow_version": run.workflow_version,
        "execution_mode": run.execution_mode,
        "status": run.status,
        "case_revision": run.case_revision,
        "idempotency_key": run.idempotency_key,
        "is_stale": run.is_stale,
        "current_node": run.current_node,
        "resume_from_stage": run.resume_from_stage,
        "pause_requested": run.pause_requested,
        "cancel_requested": run.cancel_requested,
        "blocked_reason": run.blocked_reason,
        "input_snapshot": dict(run.input_snapshot or {}),
        "result_summary": dict(run.result_summary or {}),
        "stage_timings_ms": dict(run.stage_timings_ms or {}),
        "warnings": list(run.warnings or []),
        "errors": list(run.errors or []),
        "duration_ms": float(run.duration_ms) if run.duration_ms is not None else None,
        "aws_cost_usd": str(run.aws_cost_usd),
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "created_at": run.created_at.isoformat(),
        "updated_at": run.updated_at.isoformat(),
    }


def serialize_stage_run(st: OrchestrationStageRun) -> dict[str, Any]:
    return {
        "id": str(st.id),
        "orchestration_run_id": str(st.orchestration_run_id),
        "stage_name": st.stage_name,
        "label": STAGE_METADATA.get(st.stage_name, {}).get("label", st.stage_name),
        "agent_name": st.agent_name,
        "responsibility": STAGE_METADATA.get(st.stage_name, {}).get("responsibility", ""),
        "status": st.status,
        "execution_method": st.execution_method,
        "fingerprint": st.fingerprint,
        "cache_decision": st.cache_decision,
        "cache_reuse_reason": st.cache_reuse_reason,
        "attempt_count": st.attempt_count,
        "duration_ms": float(st.duration_ms) if st.duration_ms is not None else None,
        "input_count": st.input_count,
        "output_count": st.output_count,
        "warning_count": st.warning_count,
        "error_message": st.error_message,
        "output_summary": dict(st.output_summary or {}),
        "started_at": st.started_at.isoformat() if st.started_at else None,
        "completed_at": st.completed_at.isoformat() if st.completed_at else None,
    }


def _emit_event(
    session: Session,
    run_id: uuid.UUID,
    case_id: uuid.UUID,
    event_type: str,
    message: str,
    *,
    stage_name: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    session.add(
        OrchestrationEvent(
            orchestration_run_id=run_id,
            investigation_case_id=case_id,
            event_type=event_type,
            stage_name=stage_name,
            message=message,
            detail=detail or {},
        )
    )


def _compute_idempotency_key(
    case_id: uuid.UUID,
    execution_mode: str,
    doc_ids: list[str],
    force_reprocess: bool,
    custom_key: str | None = None,
) -> str:
    if custom_key:
        return custom_key[:128]
    raw = json.dumps(
        {
            "case_id": str(case_id),
            "mode": execution_mode,
            "docs": sorted(doc_ids),
            "force": force_reprocess,
            "ts": str(uuid.uuid4()) if force_reprocess else _utcnow().strftime("%Y-%m-%dT%H:%M"),
        },
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:64]


def create_orchestration_run(
    session: Session,
    *,
    case_id: uuid.UUID,
    execution_mode: str = "standard",
    selected_document_ids: list[str] | None = None,
    force_reprocess: bool = False,
    idempotency_key: str | None = None,
    request_id: str | None = None,
) -> tuple[OrchestrationRun, bool]:
    """Create a queued BRAHMA run (or return existing active/idempotent run)."""
    case = session.get(InvestigationCase, case_id)
    if case is None:
        raise CaseServiceError("Investigation case not found.", status_code=404, error_code="CASE_NOT_FOUND")
    if execution_mode not in {"standard", "hybrid_local_ai", "incremental", "research_benchmark"}:
        raise CaseServiceError(f"Unsupported execution_mode '{execution_mode}'.", status_code=422, error_code="INVALID_MODE")

    # Prevent duplicate concurrent active runs for the same case
    active = session.execute(
        select(OrchestrationRun).where(
            OrchestrationRun.investigation_case_id == case_id,
            OrchestrationRun.status.in_(("QUEUED", "RUNNING")),
        )
    ).scalar_one_or_none()
    if active is not None:
        return active, True

    docs_stmt = select(Document).where(Document.investigation_case_id == case_id, Document.archived_at.is_(None))
    if selected_document_ids:
        docs_stmt = docs_stmt.where(Document.id.in_([uuid.UUID(d) for d in selected_document_ids]))
    docs = list(session.execute(docs_stmt).scalars())
    doc_ids = [str(d.id) for d in docs]

    idem = _compute_idempotency_key(case_id, execution_mode, doc_ids, force_reprocess, idempotency_key)
    existing_idem = session.execute(
        select(OrchestrationRun).where(OrchestrationRun.idempotency_key == idem)
    ).scalar_one_or_none()
    if existing_idem is not None and not force_reprocess:
        return existing_idem, True

    # Mark older runs stale if forcing reprocess
    if force_reprocess:
        older = list(
            session.execute(
                select(OrchestrationRun).where(
                    OrchestrationRun.investigation_case_id == case_id,
                    OrchestrationRun.is_stale.is_(False),
                )
            ).scalars()
        )
        for o in older:
            o.is_stale = True

    run = OrchestrationRun(
        investigation_case_id=case_id,
        workflow_version=BRAHMA_VERSION,
        execution_mode=execution_mode,
        status="QUEUED",
        case_revision=int(getattr(case, "revision", 1) or 1),
        idempotency_key=idem,
        owner_token=str(uuid.uuid4())[:32],
        input_snapshot={
            "selected_document_ids": doc_ids,
            "force_reprocess": force_reprocess,
            "aws_execution_enabled": False,
        },
        state_snapshot={},
        result_summary={},
        stage_timings_ms={},
        warnings=[],
        errors=[],
        aws_cost_usd=Decimal(0),
    )
    session.add(run)
    session.flush()

    for stage in STAGE_ORDER:
        meta = STAGE_METADATA[stage]
        session.add(
            OrchestrationStageRun(
                orchestration_run_id=run.id,
                investigation_case_id=case_id,
                stage_name=stage,
                agent_name=meta["agent_name"],
                status="PENDING",
                execution_method="pending",
                cache_decision="miss",
            )
        )
    _emit_event(session, run.id, case_id, "RUN_QUEUED", f"Queued BRAHMA workflow ({execution_mode}) with {len(doc_ids)} document(s).")
    record_audit_event(
        session,
        case_id=case_id,
        event_type="brahma_run_queued",
        resource_type="orchestration_run",
        resource_id=str(run.id),
        action="run_queued",
        request_id=request_id,
        metadata={"execution_mode": execution_mode, "documents": len(doc_ids)},
    )
    session.flush()
    return run, False


def _latest_completed_stage_fingerprint(session: Session, case_id: uuid.UUID, stage_name: str, exclude_run_id: uuid.UUID) -> str | None:
    row = session.execute(
        select(OrchestrationStageRun.fingerprint)
        .join(OrchestrationRun, OrchestrationRun.id == OrchestrationStageRun.orchestration_run_id)
        .where(
            OrchestrationStageRun.investigation_case_id == case_id,
            OrchestrationStageRun.stage_name == stage_name,
            OrchestrationStageRun.status.in_(("COMPLETED", "REUSED")),
            OrchestrationRun.id != exclude_run_id,
            OrchestrationRun.status.in_(("COMPLETED", "PARTIAL")),
        )
        .order_by(OrchestrationRun.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    return row


def execute_orchestration_run(run_id: uuid.UUID, db_url: str, settings: Settings) -> None:
    """Execute the real compiled LangGraph BRAHMA workflow against PostgreSQL."""
    t_start = time.perf_counter()
    storage = LocalStorageProvider(settings.LOCAL_STORAGE_PATH)
    seq_box = {"seq": 0}

    with session_scope(db_url) as s:
        run = s.get(OrchestrationRun, run_id)
        if run is None:
            return
        if run.cancel_requested:
            run.status = "CANCELLED"
            run.completed_at = _utcnow()
            return
        case_id = run.investigation_case_id
        exec_mode = run.execution_mode
        force_reprocess = bool((run.input_snapshot or {}).get("force_reprocess"))
        sel_docs = list((run.input_snapshot or {}).get("selected_document_ids") or [])
        run.status = "RUNNING"
        run.started_at = run.started_at or _utcnow()
        run.updated_at = _utcnow()
        _emit_event(s, run.id, case_id, "RUN_STARTED", f"Started BRAHMA LangGraph execution ({exec_mode}).")

    def _control_check(rid_str: str) -> dict[str, bool]:
        with session_scope(db_url) as s:
            r = s.get(OrchestrationRun, uuid.UUID(rid_str))
            if r is None:
                return {"cancel_requested": True, "pause_requested": False}
            return {"cancel_requested": bool(r.cancel_requested), "pause_requested": bool(r.pause_requested)}

    def _on_stage_start(stage: str, state: BrahmaState) -> None:
        with session_scope(db_url) as s:
            r = s.get(OrchestrationRun, run_id)
            if r is not None:
                r.current_node = stage
                r.updated_at = _utcnow()
            st = s.execute(
                select(OrchestrationStageRun).where(
                    OrchestrationStageRun.orchestration_run_id == run_id,
                    OrchestrationStageRun.stage_name == stage,
                )
            ).scalar_one_or_none()
            if st is not None:
                st.status = "RUNNING"
                st.started_at = _utcnow()
                st.attempt_count = int(st.attempt_count or 0) + 1
            _emit_event(s, run_id, case_id, "STAGE_STARTED", f"Stage '{stage}' started.", stage_name=stage)

    def _on_stage_finish(stage: str, state: BrahmaState, outcome: dict[str, Any]) -> None:
        seq_box["seq"] += 1
        with session_scope(db_url) as s:
            st = s.execute(
                select(OrchestrationStageRun).where(
                    OrchestrationStageRun.orchestration_run_id == run_id,
                    OrchestrationStageRun.stage_name == stage,
                )
            ).scalar_one_or_none()
            st_status = str(outcome.get("stage_status") or "COMPLETED")
            if st is not None:
                st.status = st_status
                st.execution_method = str(outcome.get("method") or "deterministic")
                st.fingerprint = state.get("stage_fingerprints", {}).get(stage)
                st.cache_decision = str(outcome.get("cache_decision") or ("hit" if st_status == "REUSED" else "miss"))
                st.cache_reuse_reason = outcome.get("cache_reuse_reason")
                st.duration_ms = Decimal(str(round(float(outcome.get("duration_ms") or 0.0), 3)))
                st.input_count = int(outcome.get("input_count") or 0)
                st.output_count = int(outcome.get("output_count") or 0)
                st.warning_count = len(outcome.get("warnings") or [])
                st.error_message = str(outcome.get("error")) if outcome.get("error") else None
                st.output_summary = dict(outcome.get("summary") or {})
                st.completed_at = _utcnow()
            # Persist lightweight durable checkpoint
            safe_state = {
                "current_node": state.get("current_node"),
                "completed_nodes": list(state.get("completed_nodes") or []),
                "reused_nodes": list(state.get("reused_nodes") or []),
                "failed_nodes": list(state.get("failed_nodes") or []),
                "skipped_nodes": list(state.get("skipped_nodes") or []),
                "stage_statuses": dict(state.get("stage_statuses") or {}),
                "stage_fingerprints": dict(state.get("stage_fingerprints") or {}),
                "ocr_run_ids": dict(state.get("ocr_run_ids") or {}),
                "intelligence_run_ids": dict(state.get("intelligence_run_ids") or {}),
                "entity_run_id": state.get("entity_run_id"),
                "graph_fingerprint": state.get("graph_fingerprint"),
                "reasoning_run_id": state.get("reasoning_run_id"),
                "temporal_run_id": state.get("temporal_run_id"),
            }
            s.add(
                OrchestrationCheckpoint(
                    orchestration_run_id=run_id,
                    investigation_case_id=case_id,
                    seq_no=seq_box["seq"],
                    stage_name=stage,
                    stage_status=st_status,
                    state_payload=safe_state,
                )
            )
            _emit_event(
                s,
                run_id,
                case_id,
                "STAGE_FINISHED",
                f"Stage '{stage}' finished with status {st_status}.",
                stage_name=stage,
                detail={"duration_ms": outcome.get("duration_ms"), "cache_decision": outcome.get("cache_decision")},
            )

    # --- Node Implementations ---
    def _preflight(state: BrahmaState) -> dict[str, Any]:
        with session_scope(db_url) as s:
            case = s.get(InvestigationCase, case_id)
            if case is None:
                return {"stage_status": "FAILED", "error": "Case not found.", "state_patch": {"final_status": "BLOCKED", "blocked_reason": "Case not found."}}
            if settings.AWS_EXECUTION_ENABLED:
                return {"stage_status": "FAILED", "error": "AWS execution must remain disabled in Phase 5A."}
            docs = list(s.execute(select(Document).where(Document.investigation_case_id == case_id, Document.archived_at.is_(None))).scalars())
            doc_ids = [str(d.id) for d in docs] if not sel_docs else sel_docs
            if not doc_ids:
                return {
                    "stage_status": "COMPLETED",
                    "method": "deterministic",
                    "input_count": 0,
                    "output_count": 0,
                    "summary": {"case_number": case.case_number, "documents": 0, "blocked": True},
                    "warnings": ["No active documents available for investigation."],
                    "state_patch": {
                        "selected_document_ids": [],
                        "final_status": "BLOCKED",
                        "blocked_reason": "No documents uploaded to this investigation case.",
                    },
                }
            return {
                "stage_status": "COMPLETED",
                "method": "deterministic",
                "input_count": len(doc_ids),
                "output_count": len(doc_ids),
                "summary": {"case_number": case.case_number, "documents": len(doc_ids), "aws_execution": False},
                "state_patch": {"selected_document_ids": doc_ids, "llm_available": settings.LLM_PROVIDER != "mock" and exec_mode == "hybrid_local_ai"},
            }

    def _integrity(state: BrahmaState) -> dict[str, Any]:
        eligible: list[str] = []
        ver_ids: list[str] = []
        skipped: dict[str, str] = {}
        with session_scope(db_url) as s:
            for did in state.get("selected_document_ids") or []:
                d = s.get(Document, uuid.UUID(did))
                if d is None or d.investigation_case_id != case_id:
                    skipped[did] = "Document missing or belongs to another case."
                    continue
                if d.archived_at is not None:
                    skipped[did] = "Document is archived."
                    continue
                ver = s.execute(
                    select(DocumentVersion).where(DocumentVersion.document_id == d.id).order_by(DocumentVersion.version_number.desc()).limit(1)
                ).scalar_one_or_none()
                if ver is None:
                    skipped[did] = "No active document version found."
                    continue
                eligible.append(did)
                ver_ids.append(str(ver.id))
        fp = compute_stage_fingerprint("integrity_validation", {"eligible": sorted(eligible), "versions": sorted(ver_ids)})
        return {
            "stage_status": "COMPLETED",
            "method": "deterministic",
            "input_count": len(state.get("selected_document_ids") or []),
            "output_count": len(eligible),
            "summary": {"eligible_documents": len(eligible), "skipped_documents": len(skipped)},
            "warnings": [f"Skipped {k}: {v}" for k, v in skipped.items()],
            "state_patch": {
                "eligible_document_ids": eligible,
                "selected_document_version_ids": ver_ids,
                "skipped_document_reasons": skipped,
                "stage_fingerprints": {**state.get("stage_fingerprints", {}), "integrity_validation": fp},
            },
        }

    def _ocr(state: BrahmaState) -> dict[str, Any]:
        ocr_map: dict[str, str] = {}
        reused_cnt = 0
        executed_cnt = 0
        warnings: list[str] = []
        with session_scope(db_url) as s:
            case = s.get(InvestigationCase, case_id)
            lang = get_recommended_language(case.state if case else None)
            for did in state.get("eligible_document_ids") or []:
                try:
                    ocr_run, created = start_document_ocr(
                        s,
                        db_url=db_url,
                        document_id=uuid.UUID(did),
                        version_id=None,
                        languages=lang,
                        preprocessing_profile="minimal",
                        force_reprocess=force_reprocess and exec_mode != "incremental",
                        settings=settings,
                        storage=storage,
                        run_sync=True,
                    )
                    ocr_map[did] = str(ocr_run.id)
                    if created:
                        executed_cnt += 1
                    else:
                        reused_cnt += 1
                except Exception as exc:
                    warnings.append(f"OCR skipped/failed for {did}: {exc}")
        all_reused = reused_cnt > 0 and executed_cnt == 0 and not warnings
        fp = compute_stage_fingerprint("ocr_coordinator", {"ocr_runs": ocr_map})
        return {
            "stage_status": "REUSED" if all_reused else ("COMPLETED" if ocr_map else "FAILED"),
            "method": "ocr_tesseract_cached" if all_reused else "ocr_tesseract",
            "cache_decision": "hit" if all_reused else ("partial" if reused_cnt else "miss"),
            "cache_reuse_reason": f"Reused {reused_cnt}/{len(ocr_map)} compatible OCR runs." if reused_cnt else None,
            "input_count": len(state.get("eligible_document_ids") or []),
            "output_count": len(ocr_map),
            "warnings": warnings,
            "summary": {"ocr_runs": len(ocr_map), "reused": reused_cnt, "executed": executed_cnt},
            "state_patch": {
                "ocr_run_ids": ocr_map,
                "stage_fingerprints": {**state.get("stage_fingerprints", {}), "ocr_coordinator": fp},
            },
        }

    def _doc_intel(state: BrahmaState) -> dict[str, Any]:
        intel_map: dict[str, str] = {}
        reused_cnt = 0
        executed_cnt = 0
        total_fields = 0
        warnings: list[str] = []
        target_mode = "hybrid_local_llm" if exec_mode == "hybrid_local_ai" and state.get("llm_available") else "deterministic_only"
        fallback_used = exec_mode == "hybrid_local_ai" and not state.get("llm_available")
        if fallback_used:
            warnings.append("Local LLM unavailable; fell back to deterministic extraction (cloud disabled).")

        with session_scope(db_url) as s:
            for did, ocr_id in (state.get("ocr_run_ids") or {}).items():
                try:
                    ir, fields, hit = run_document_intelligence(
                        s,
                        document_id=uuid.UUID(did),
                        settings=settings,
                        ocr_run_id=uuid.UUID(ocr_id),
                        execution_mode=target_mode,
                        force_reprocess=force_reprocess and exec_mode != "incremental",
                    )
                    intel_map[did] = str(ir.id)
                    total_fields += len(fields)
                    if hit:
                        reused_cnt += 1
                    else:
                        executed_cnt += 1
                except Exception as exc:
                    warnings.append(f"Intelligence failed for {did}: {exc}")
        all_reused = reused_cnt > 0 and executed_cnt == 0 and not warnings
        fp = compute_stage_fingerprint("document_intelligence", {"intel_runs": intel_map, "mode": target_mode})
        return {
            "stage_status": "REUSED" if all_reused else ("COMPLETED" if intel_map else "FAILED"),
            "method": target_mode,
            "cache_decision": "hit" if all_reused else ("partial" if reused_cnt else "miss"),
            "cache_reuse_reason": f"Reused {reused_cnt}/{len(intel_map)} intelligence runs." if reused_cnt else None,
            "input_count": len(state.get("ocr_run_ids") or {}),
            "output_count": total_fields,
            "warnings": warnings,
            "summary": {"intelligence_runs": len(intel_map), "total_fields": total_fields, "reused": reused_cnt, "executed": executed_cnt},
            "state_patch": {
                "intelligence_run_ids": intel_map,
                "llm_fallback_used": fallback_used,
                "stage_fingerprints": {**state.get("stage_fingerprints", {}), "document_intelligence": fp},
            },
        }

    def _entity(state: BrahmaState) -> dict[str, Any]:
        with session_scope(db_url) as s:
            erun, hit = resolve_case_entities(
                s,
                case_id=case_id,
                selected_document_ids=state.get("eligible_document_ids"),
                force_reprocess=force_reprocess and exec_mode != "incremental",
            )
            summary = dict(erun.summary or {})
            has_anchors = int(summary.get("resolved_entities", 0)) > 0
            fp = compute_stage_fingerprint("entity_intelligence", {"entity_run_id": str(erun.id), "intel": state.get("intelligence_run_ids")})
            return {
                "stage_status": "REUSED" if hit else "COMPLETED",
                "method": "deterministic",
                "cache_decision": "hit" if hit else "miss",
                "cache_reuse_reason": "Compatible entity run cache hit." if hit else None,
                "input_count": len(state.get("intelligence_run_ids") or {}),
                "output_count": int(summary.get("resolved_entities", 0)),
                "summary": summary,
                "state_patch": {
                    "entity_run_id": str(erun.id),
                    "has_entity_anchors": has_anchors,
                    "stage_fingerprints": {**state.get("stage_fingerprints", {}), "entity_intelligence": fp},
                },
            }

    def _graph(state: BrahmaState) -> dict[str, Any]:
        with session_scope(db_url) as s:
            erid = uuid.UUID(state["entity_run_id"]) if state.get("entity_run_id") else None
            payload, build_ms = load_case_knowledge_graph(s, case_id=case_id, entity_run_id=erid, include_candidates=False)
            g_fp = hashlib.sha256(
                json.dumps({"n": len(payload.nodes), "e": len(payload.edges), "er": state.get("entity_run_id")}, sort_keys=True).encode("utf-8")
            ).hexdigest()[:24]
            fp = compute_stage_fingerprint("knowledge_graph", {"graph_fp": g_fp})
            return {
                "stage_status": "COMPLETED",
                "method": "networkx_multidigraph",
                "input_count": len(payload.nodes),
                "output_count": len(payload.edges),
                "summary": {"nodes": len(payload.nodes), "edges": len(payload.edges), "build_ms": round(build_ms, 2), "graph_fingerprint": g_fp},
                "state_patch": {
                    "graph_fingerprint": g_fp,
                    "stage_fingerprints": {**state.get("stage_fingerprints", {}), "knowledge_graph": fp},
                },
            }

    def _reasoning(state: BrahmaState) -> dict[str, Any]:
        if len(state.get("eligible_document_ids") or []) < 2:
            return {"stage_status": "SKIPPED", "method": "deterministic", "summary": {"reason": "Single-document case; cross-document comparison skipped."}}
        with session_scope(db_url) as s:
            rr, hit = run_case_reasoning(
                s,
                case_id=case_id,
                selected_document_ids=state.get("eligible_document_ids"),
                force_reprocess=force_reprocess and exec_mode != "incremental",
            )
            summary = dict(rr.summary or {})
            fp = compute_stage_fingerprint("cross_document_reasoning", {"reasoning_run_id": str(rr.id)})
            return {
                "stage_status": "REUSED" if hit else "COMPLETED",
                "method": "deterministic_rules_d01_d12",
                "cache_decision": "hit" if hit else "miss",
                "cache_reuse_reason": "Compatible reasoning run cache hit." if hit else None,
                "input_count": len(state.get("eligible_document_ids") or []),
                "output_count": int(summary.get("findings_generated", 0)),
                "summary": summary,
                "state_patch": {
                    "reasoning_run_id": str(rr.id),
                    "stage_fingerprints": {**state.get("stage_fingerprints", {}), "cross_document_reasoning": fp},
                },
            }

    def _temporal(state: BrahmaState) -> dict[str, Any]:
        with session_scope(db_url) as s:
            tr, hit = run_case_temporal_analysis(
                s,
                case_id=case_id,
                force_reprocess=force_reprocess and exec_mode != "incremental",
            )
            summary = dict(tr.summary or {})
            has_dates = int(summary.get("dated_events", 0)) > 0
            fp = compute_stage_fingerprint("temporal_reasoning", {"temporal_run_id": str(tr.id)})
            return {
                "stage_status": "REUSED" if hit else "COMPLETED",
                "method": "deterministic_temporal_intervals",
                "cache_decision": "hit" if hit else "miss",
                "cache_reuse_reason": "Compatible temporal run cache hit." if hit else None,
                "input_count": int(summary.get("documents_examined", 0)),
                "output_count": int(summary.get("events_reconstructed", 0)),
                "warnings": [] if has_dates else ["No dated events found; temporal analysis recorded as insufficient evidence."],
                "summary": summary,
                "state_patch": {
                    "temporal_run_id": str(tr.id),
                    "has_usable_dates": has_dates,
                    "stage_fingerprints": {**state.get("stage_fingerprints", {}), "temporal_reasoning": fp},
                },
            }

    def _critic(state: BrahmaState) -> dict[str, Any]:
        with session_scope(db_url) as s:
            vr, hit = run_case_verification(s, case_id=case_id, method="method_c_full_critic", force_reprocess=force_reprocess and exec_mode != "incremental")
            summary = dict(vr.summary or {})
            fp = compute_stage_fingerprint("verification_critic", {"verification_run_id": str(vr.id)})
            return {
                "stage_status": "REUSED" if hit else "COMPLETED",
                "method": "independent_critic_v01_v10",
                "cache_decision": "hit" if hit else "miss",
                "cache_reuse_reason": "Compatible verification run cache hit." if hit else None,
                "input_count": int(summary.get("findings_examined", 0)),
                "output_count": int(summary.get("supported", 0)) + int(summary.get("supported_with_qualifications", 0)),
                "summary": summary,
                "state_patch": {
                    "verification_run_id": str(vr.id),
                    "stage_fingerprints": {**state.get("stage_fingerprints", {}), "verification_critic": fp},
                },
            }

    def _gate(state: BrahmaState) -> dict[str, Any]:
        with session_scope(db_url) as s:
            queue = build_review_queue(s, case_id=case_id)
            q_cnt = len(queue)
            warns = list(state.get("warnings") or [])
            checks = {
                "has_ocr": bool(state.get("ocr_run_ids")),
                "has_intelligence": bool(state.get("intelligence_run_ids")),
                "has_entities": bool(state.get("entity_run_id")),
                "has_graph": bool(state.get("graph_fingerprint")),
                "has_temporal": bool(state.get("temporal_run_id")),
                "review_queue_items": q_cnt,
                "aws_execution_disabled": not settings.AWS_EXECUTION_ENABLED,
            }
            return {
                "stage_status": "COMPLETED",
                "method": "deterministic_completeness_gate",
                "input_count": len(state.get("completed_nodes") or []),
                "output_count": q_cnt,
                "summary": checks,
                "state_patch": {"review_queue_count": q_cnt},
                "warnings": warns[:0],  # don't duplicate existing warnings
            }

    def _report(state: BrahmaState) -> dict[str, Any]:
        with session_scope(db_url) as s:
            rep, reused = generate_case_report(s, case_id=case_id, force_new_version=False)
            fp = compute_stage_fingerprint("report_generation", {"report_id": str(rep.id), "hash": rep.content_hash})
            return {
                "stage_status": "REUSED" if reused else "COMPLETED",
                "method": "deterministic_report_14_section",
                "cache_decision": "hit" if reused else "miss",
                "cache_reuse_reason": "Identical report input fingerprint reused." if reused else None,
                "input_count": int((rep.executive_summary or {}).get("findings_examined", 0)),
                "output_count": int(len((rep.payload or {}).get("sections", []))),
                "summary": {
                    "report_id": str(rep.id),
                    "report_number": rep.report_number,
                    "version": rep.version_number,
                    "status": rep.status,
                    "content_hash": rep.content_hash[:16],
                },
                "state_patch": {
                    "report_id": str(rep.id),
                    "stage_fingerprints": {**state.get("stage_fingerprints", {}), "report_generation": fp},
                },
            }

    def _assemble(state: BrahmaState) -> dict[str, Any]:
        outputs = state.get("stage_outputs") or {}
        final_status = state.get("final_status") or ("PARTIAL" if state.get("failed_nodes") else ("BLOCKED" if state.get("blocked_reason") else "COMPLETED"))
        res_summary = {
            "final_status": final_status,
            "execution_mode": exec_mode,
            "documents_processed": len(state.get("ocr_run_ids") or {}),
            "documents_skipped": len(state.get("skipped_document_reasons") or {}),
            "fields_extracted": int((outputs.get("document_intelligence") or {}).get("total_fields", 0)),
            "resolved_entities": int((outputs.get("entity_intelligence") or {}).get("resolved_entities", 0)),
            "graph_nodes": int((outputs.get("knowledge_graph") or {}).get("nodes", 0)),
            "graph_edges": int((outputs.get("knowledge_graph") or {}).get("edges", 0)),
            "discrepancies_found": int((outputs.get("cross_document_reasoning") or {}).get("findings_generated", 0)),
            "temporal_events": int((outputs.get("temporal_reasoning") or {}).get("events_reconstructed", 0)),
            "report_id": state.get("report_id"),
            "report_number": (outputs.get("report_generation") or {}).get("report_number"),
            "review_queue_count": int(state.get("review_queue_count") or 0),
            "reused_stages": list(state.get("reused_nodes") or []),
            "skipped_stages": list(state.get("skipped_nodes") or []),
            "failed_stages": list(state.get("failed_nodes") or []),
            "llm_fallback_used": bool(state.get("llm_fallback_used")),
            "aws_cost_usd": "0.000000",
        }
        return {
            "stage_status": "COMPLETED",
            "method": "deterministic_assembly",
            "input_count": len(outputs),
            "output_count": len(res_summary),
            "summary": res_summary,
            "state_patch": {"result_summary": res_summary, "final_status": final_status},
        }

    handlers = NodeHandlers(
        handlers={
            "preflight": _preflight,
            "integrity_validation": _integrity,
            "ocr_coordinator": _ocr,
            "document_intelligence": _doc_intel,
            "entity_intelligence": _entity,
            "knowledge_graph": _graph,
            "cross_document_reasoning": _reasoning,
            "temporal_reasoning": _temporal,
            "verification_critic": _critic,
            "evidence_completeness_gate": _gate,
            "report_generation": _report,
            "result_assembly": _assemble,
        },
        control_check=_control_check,
        on_stage_start=_on_stage_start,
        on_stage_finish=_on_stage_finish,
        max_retries=1,
    )

    init_state: BrahmaState = {
        "investigation_case_id": str(case_id),
        "workflow_run_id": str(run_id),
        "execution_mode": exec_mode,
        "research_mode": exec_mode == "research_benchmark",
    }

    final_state = execute_brahma_workflow(init_state, handlers)
    total_ms = round((time.perf_counter() - t_start) * 1000, 2)

    with session_scope(db_url) as s:
        r = s.get(OrchestrationRun, run_id)
        if r is not None:
            r.status = str(final_state.get("final_status") or "COMPLETED")
            r.current_node = final_state.get("current_node")
            r.resume_from_stage = final_state.get("resume_from_stage")
            r.blocked_reason = final_state.get("blocked_reason")
            r.state_snapshot = {
                "completed_nodes": list(final_state.get("completed_nodes") or []),
                "reused_nodes": list(final_state.get("reused_nodes") or []),
                "failed_nodes": list(final_state.get("failed_nodes") or []),
                "skipped_nodes": list(final_state.get("skipped_nodes") or []),
                "ocr_run_ids": dict(final_state.get("ocr_run_ids") or {}),
                "intelligence_run_ids": dict(final_state.get("intelligence_run_ids") or {}),
                "entity_run_id": final_state.get("entity_run_id"),
                "graph_fingerprint": final_state.get("graph_fingerprint"),
                "reasoning_run_id": final_state.get("reasoning_run_id"),
                "temporal_run_id": final_state.get("temporal_run_id"),
            }
            r.result_summary = dict(final_state.get("result_summary") or {})
            r.stage_timings_ms = dict(final_state.get("stage_timings_ms") or {})
            r.warnings = list(final_state.get("warnings") or [])
            r.errors = list(final_state.get("errors") or [])
            r.duration_ms = Decimal(str(total_ms))
            r.completed_at = _utcnow()
            r.updated_at = _utcnow()
            _emit_event(s, run_id, case_id, "RUN_FINISHED", f"BRAHMA workflow finished: {r.status} ({total_ms} ms).")


def submit_orchestration_run(run_id: uuid.UUID, db_url: str, settings: Settings, *, run_sync: bool = False) -> None:
    if run_sync:
        execute_orchestration_run(run_id, db_url, settings)
    else:
        _BRAHMA_EXECUTOR.submit(execute_orchestration_run, run_id, db_url, settings)


def build_review_queue(
    session: Session,
    *,
    case_id: uuid.UUID,
    agent: str | None = None,
    priority: str | None = None,
    status_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Aggregate unified human review items from existing Intelligence, Entity, Discrepancy & Temporal tables."""
    items: list[dict[str, Any]] = []

    # 1. Ambiguous/unsupported extracted fields
    f_rows = list(
        session.execute(
            select(DocumentIntelligenceField)
            .join(DocumentIntelligenceRun, DocumentIntelligenceRun.id == DocumentIntelligenceField.intelligence_run_id)
            .where(
                DocumentIntelligenceField.investigation_case_id == case_id,
                DocumentIntelligenceField.evidence_match_status.in_(("REQUIRES_REVIEW", "UNSUPPORTED", "AMBIGUOUS_MATCH")),
                DocumentIntelligenceField.review_status == "OPEN",
            )
            .limit(40)
        ).scalars()
    )
    for f in f_rows:
        items.append(
            {
                "id": f"field:{f.id}",
                "case_id": str(case_id),
                "agent": "document_intelligence",
                "category": "EVIDENCE_VERIFICATION",
                "priority": "HIGH" if f.evidence_match_status == "UNSUPPORTED" else "MEDIUM",
                "reason": f"Field '{f.field_name}' ({f.raw_value}) is {f.evidence_match_status}.",
                "recommended_action": "Open Document Intelligence and verify or correct the source span.",
                "source_link": f"/cases/{case_id}/documents/{f.document_id}/intelligence",
                "status": f.review_status,
                "document_id": str(f.document_id),
            }
        )

    # 2. Conflicting/possible entity matches
    er = latest_entity_run(session, case_id)
    if er is not None:
        m_rows = list(
            session.execute(
                select(EntityCandidateMatchModel)
                .where(
                    EntityCandidateMatchModel.entity_run_id == er.id,
                    EntityCandidateMatchModel.match_status.in_(("CONFLICTING_IDENTITY", "STRONG_CANDIDATE", "REQUIRES_REVIEW")),
                )
                .limit(40)
            ).scalars()
        )
        for m in m_rows:
            items.append(
                {
                    "id": f"match:{m.id}",
                    "case_id": str(case_id),
                    "agent": "entity_intelligence",
                    "category": "ENTITY_MATCH",
                    "priority": "HIGH" if m.match_status == "CONFLICTING_IDENTITY" else "MEDIUM",
                    "reason": f"Candidate match ({m.match_status}, score {m.similarity_score}).",
                    "recommended_action": "Review and confirm or reject match in Entity Explorer.",
                    "source_link": "/entities",
                    "status": "OPEN",
                    "document_id": None,
                }
            )

    # 3. Open discrepancy findings
    rr = latest_reasoning_run(session, case_id)
    if rr is not None:
        d_rows = list(
            session.execute(
                select(DiscrepancyFinding)
                .where(DiscrepancyFinding.reasoning_run_id == rr.id, DiscrepancyFinding.review_status == "OPEN")
                .limit(40)
            ).scalars()
        )
        for d in d_rows:
            items.append(
                {
                    "id": f"finding:{d.id}",
                    "case_id": str(case_id),
                    "agent": "cross_document_reasoning",
                    "category": d.category,
                    "priority": d.severity if d.severity in {"HIGH", "MEDIUM", "LOW"} else "LOW",
                    "reason": f"{d.rule_id}: {d.title}",
                    "recommended_action": d.recommended_verification_action or "Inspect finding evidence.",
                    "source_link": "/discrepancies",
                    "status": d.review_status,
                    "document_id": d.source_document_ids[0] if d.source_document_ids else None,
                }
            )

    # 4. Ambiguous / invalid temporal events
    tr = latest_temporal_run(session, case_id)
    if tr is not None:
        t_rows = list(
            session.execute(
                select(TemporalEvent)
                .where(
                    TemporalEvent.temporal_run_id == tr.id,
                    TemporalEvent.date_precision.in_(("AMBIGUOUS", "INVALID")),
                    TemporalEvent.review_status == "OPEN",
                )
                .limit(40)
            ).scalars()
        )
        for t in t_rows:
            items.append(
                {
                    "id": f"event:{t.id}",
                    "case_id": str(case_id),
                    "agent": "temporal_reasoning",
                    "category": "TEMPORAL_UNCERTAINTY",
                    "priority": "MEDIUM",
                    "reason": f"Event '{t.title}' has {t.date_precision} date ({t.raw_date}).",
                    "recommended_action": "Verify date on source document in Timeline.",
                    "source_link": "/timeline",
                    "status": t.review_status,
                    "document_id": t.source_document_id,
                }
            )

    if agent:
        items = [i for i in items if i["agent"] == agent]
    if priority:
        items = [i for i in items if i["priority"] == priority]
    if status_filter:
        items = [i for i in items if i["status"] == status_filter]
    return items


def compare_orchestration_runs(run_a: OrchestrationRun, run_b: OrchestrationRun) -> dict[str, Any]:
    sa = dict(run_a.result_summary or {})
    sb = dict(run_b.result_summary or {})
    keys = (
        "documents_processed",
        "fields_extracted",
        "resolved_entities",
        "graph_nodes",
        "graph_edges",
        "discrepancies_found",
        "temporal_events",
        "review_queue_count",
    )
    deltas = {k: int(sb.get(k, 0)) - int(sa.get(k, 0)) for k in keys}
    return {
        "run_a_id": str(run_a.id),
        "run_b_id": str(run_b.id),
        "run_a_duration_ms": float(run_a.duration_ms) if run_a.duration_ms is not None else None,
        "run_b_duration_ms": float(run_b.duration_ms) if run_b.duration_ms is not None else None,
        "run_a_reused_stages": list(sa.get("reused_stages") or []),
        "run_b_reused_stages": list(sb.get("reused_stages") or []),
        "deltas": deltas,
    }


def export_orchestration_csv(stages: list[OrchestrationStageRun]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["stage_name", "agent_name", "status", "execution_method", "cache_decision", "attempt_count", "duration_ms", "input_count", "output_count", "warning_count", "error_message"])
    for st in stages:
        w.writerow(
            [
                csv_safe(st.stage_name),
                csv_safe(st.agent_name),
                csv_safe(st.status),
                csv_safe(st.execution_method),
                csv_safe(st.cache_decision),
                st.attempt_count,
                float(st.duration_ms) if st.duration_ms is not None else "",
                st.input_count,
                st.output_count,
                st.warning_count,
                csv_safe(st.error_message or ""),
            ]
        )
    return buf.getvalue()

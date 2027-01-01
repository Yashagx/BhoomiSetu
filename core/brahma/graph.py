"""Real compiled LangGraph StateGraph for BRAHMA multi-agent orchestration (Phase 5A).

All investigation executions pass through this compiled StateGraph with real conditional edges,
bounded retries, pause/cancel safe boundaries, and lightweight serializable state.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from langgraph.graph import END, START, StateGraph

from core.brahma.contracts import (
    BRAHMA_VERSION,
    DEFAULT_MAX_RETRIES,
    RECURSION_LIMIT,
    STAGE_ORDER,
)
from core.brahma.state import BrahmaState

NodeFn = Callable[[BrahmaState], dict[str, Any]]
ControlCheckFn = Callable[[str], dict[str, bool]]


def _utcnow_iso() -> str:
    return datetime.now(UTC).isoformat()


def _noop_handler(stage: str) -> NodeFn:
    def _fn(state: BrahmaState) -> dict[str, Any]:
        return {
            "stage_status": "SKIPPED",
            "method": "deterministic_noop",
            "summary": {"note": f"No handler registered for {stage}."},
            "warnings": [],
        }

    return _fn


@dataclass
class NodeHandlers:
    """Pluggable stage executors wired into the compiled LangGraph StateGraph."""

    handlers: dict[str, NodeFn] = field(default_factory=dict)
    control_check: ControlCheckFn | None = None
    on_stage_start: Callable[[str, BrahmaState], None] | None = None
    on_stage_finish: Callable[[str, BrahmaState, dict[str, Any]], None] | None = None
    max_retries: int = DEFAULT_MAX_RETRIES

    def get(self, stage: str) -> NodeFn:
        return self.handlers.get(stage, _noop_handler(stage))


def _wrap_node(stage: str, registry: NodeHandlers) -> Callable[[BrahmaState], BrahmaState]:
    def _node(state: BrahmaState) -> BrahmaState:
        # Safe pause / cancel check before executing node
        if registry.control_check and state.get("workflow_run_id"):
            flags = registry.control_check(state["workflow_run_id"])
            if flags.get("cancel_requested"):
                state = dict(state)
                state["cancel_requested"] = True
                state["final_status"] = "CANCELLED"
                state["current_node"] = stage
                return state
            if flags.get("pause_requested"):
                state = dict(state)
                state["pause_requested"] = True
                state["final_status"] = "PAUSED"
                state["resume_from_stage"] = stage
                state["current_node"] = stage
                return state

        cur: BrahmaState = dict(state)  # type: ignore[assignment]
        cur["current_node"] = stage
        pending = [n for n in cur.get("pending_nodes", list(STAGE_ORDER)) if n != stage]
        cur["pending_nodes"] = pending

        if registry.on_stage_start:
            registry.on_stage_start(stage, cur)

        handler = registry.get(stage)
        retries = dict(cur.get("retry_counts") or {})
        attempts = 0
        t0 = time.perf_counter()
        outcome: dict[str, Any] = {}
        last_exc: Exception | None = None

        while attempts <= registry.max_retries:
            attempts += 1
            try:
                outcome = handler(cur) or {}
                last_exc = None
                break
            except Exception as exc:  # bounded retry on unexpected node failure
                last_exc = exc
                retries[stage] = attempts
                if attempts > registry.max_retries:
                    break

        dur_ms = round((time.perf_counter() - t0) * 1000, 2)
        cur["retry_counts"] = retries

        timings = dict(cur.get("stage_timings_ms") or {})
        timings[stage] = dur_ms
        cur["stage_timings_ms"] = timings

        statuses = dict(cur.get("stage_statuses") or {})
        outputs = dict(cur.get("stage_outputs") or {})
        caches = dict(cur.get("stage_cache_decisions") or {})
        methods = dict(cur.get("stage_methods") or {})
        warnings = list(cur.get("warnings") or [])
        errors = list(cur.get("errors") or [])

        if last_exc is not None:
            st_status = "FAILED"
            err_msg = f"{last_exc.__class__.__name__}: {last_exc}"
            errors.append({"stage": stage, "error": err_msg, "attempts": attempts})
            outputs[stage] = {"error": err_msg, "attempts": attempts}
            caches[stage] = "miss"
            methods[stage] = "failed"
            cur["failed_nodes"] = [*cur.get("failed_nodes", []), stage]
            outcome = {"stage_status": "FAILED", "error": err_msg, "duration_ms": dur_ms, "attempts": attempts}
        else:
            st_status = str(outcome.get("stage_status") or "COMPLETED")
            outputs[stage] = dict(outcome.get("summary") or {})
            caches[stage] = str(outcome.get("cache_decision") or ("hit" if st_status == "REUSED" else "miss"))
            methods[stage] = str(outcome.get("method") or "deterministic")
            if outcome.get("warnings"):
                warnings.extend(str(w) for w in outcome["warnings"])
            if st_status == "REUSED":
                cur["reused_nodes"] = [*cur.get("reused_nodes", []), stage]
                cur["completed_nodes"] = [*cur.get("completed_nodes", []), stage]
            elif st_status == "COMPLETED":
                cur["completed_nodes"] = [*cur.get("completed_nodes", []), stage]
            elif st_status == "SKIPPED":
                cur["skipped_nodes"] = [*cur.get("skipped_nodes", []), stage]
            elif st_status == "FAILED":
                cur["failed_nodes"] = [*cur.get("failed_nodes", []), stage]
                if outcome.get("error"):
                    errors.append({"stage": stage, "error": str(outcome["error"]), "attempts": attempts})

            # Apply state patch emitted by handler
            patch = outcome.get("state_patch")
            if isinstance(patch, dict):
                for k, v in patch.items():
                    cur[k] = v  # type: ignore[literal-required]

        statuses[stage] = st_status
        cur["stage_statuses"] = statuses
        cur["stage_outputs"] = outputs
        cur["stage_cache_decisions"] = caches
        cur["stage_methods"] = methods
        cur["warnings"] = warnings
        cur["errors"] = errors

        if registry.on_stage_finish:
            registry.on_stage_finish(stage, cur, {**outcome, "stage_status": st_status, "duration_ms": dur_ms, "attempts": attempts})
        return cur

    return _node


def _check_abort(state: BrahmaState) -> bool:
    return bool(state.get("cancel_requested") or state.get("pause_requested"))


def _route_after_preflight(state: BrahmaState) -> str:
    if _check_abort(state):
        return "end"
    if state.get("stage_statuses", {}).get("preflight") == "FAILED" or state.get("final_status") == "BLOCKED":
        return "end"
    if not state.get("selected_document_ids"):
        return "end"
    return "integrity_validation"


def _route_after_integrity(state: BrahmaState) -> str:
    if _check_abort(state):
        return "end"
    if not state.get("eligible_document_ids"):
        return "result_assembly"
    return "ocr_coordinator"


def _route_after_ocr(state: BrahmaState) -> str:
    if _check_abort(state):
        return "end"
    if state.get("stage_statuses", {}).get("ocr_coordinator") == "FAILED" and not state.get("ocr_run_ids"):
        return "evidence_completeness_gate"
    return "document_intelligence"


def _route_after_doc_intel(state: BrahmaState) -> str:
    if _check_abort(state):
        return "end"
    if state.get("stage_statuses", {}).get("document_intelligence") == "FAILED" and not state.get("intelligence_run_ids"):
        return "evidence_completeness_gate"
    return "entity_intelligence"


def _route_after_entity(state: BrahmaState) -> str:
    if _check_abort(state):
        return "end"
    if state.get("stage_statuses", {}).get("entity_intelligence") == "FAILED":
        return "evidence_completeness_gate"
    return "knowledge_graph"


def _route_after_graph(state: BrahmaState) -> str:
    if _check_abort(state):
        return "end"
    # Single-document investigations skip cross-document reasoning & go directly to temporal
    if len(state.get("eligible_document_ids") or []) < 2:
        return "temporal_reasoning"
    return "cross_document_reasoning"


def _route_after_reasoning(state: BrahmaState) -> str:
    if _check_abort(state):
        return "end"
    return "temporal_reasoning"


def _route_after_temporal(state: BrahmaState) -> str:
    if _check_abort(state):
        return "end"
    return "verification_critic"


def _route_after_critic(state: BrahmaState) -> str:
    if _check_abort(state):
        return "end"
    return "evidence_completeness_gate"


def _route_after_gate(state: BrahmaState) -> str:
    if _check_abort(state):
        return "end"
    return "report_generation"


def _route_after_report(state: BrahmaState) -> str:
    if _check_abort(state):
        return "end"
    return "result_assembly"


def build_brahma_graph(registry: NodeHandlers):
    """Build and compile the real LangGraph StateGraph for BRAHMA."""
    g: StateGraph = StateGraph(BrahmaState)
    for stage in STAGE_ORDER:
        g.add_node(stage, _wrap_node(stage, registry))

    g.add_edge(START, "preflight")
    g.add_conditional_edges("preflight", _route_after_preflight, {"integrity_validation": "integrity_validation", "end": END})
    g.add_conditional_edges(
        "integrity_validation",
        _route_after_integrity,
        {"ocr_coordinator": "ocr_coordinator", "result_assembly": "result_assembly", "end": END},
    )
    g.add_conditional_edges(
        "ocr_coordinator",
        _route_after_ocr,
        {"document_intelligence": "document_intelligence", "evidence_completeness_gate": "evidence_completeness_gate", "end": END},
    )
    g.add_conditional_edges(
        "document_intelligence",
        _route_after_doc_intel,
        {"entity_intelligence": "entity_intelligence", "evidence_completeness_gate": "evidence_completeness_gate", "end": END},
    )
    g.add_conditional_edges(
        "entity_intelligence",
        _route_after_entity,
        {"knowledge_graph": "knowledge_graph", "evidence_completeness_gate": "evidence_completeness_gate", "end": END},
    )
    g.add_conditional_edges(
        "knowledge_graph",
        _route_after_graph,
        {"cross_document_reasoning": "cross_document_reasoning", "temporal_reasoning": "temporal_reasoning", "end": END},
    )
    g.add_conditional_edges("cross_document_reasoning", _route_after_reasoning, {"temporal_reasoning": "temporal_reasoning", "end": END})
    g.add_conditional_edges("temporal_reasoning", _route_after_temporal, {"verification_critic": "verification_critic", "end": END})
    g.add_conditional_edges("verification_critic", _route_after_critic, {"evidence_completeness_gate": "evidence_completeness_gate", "end": END})
    g.add_conditional_edges("evidence_completeness_gate", _route_after_gate, {"report_generation": "report_generation", "end": END})
    g.add_conditional_edges("report_generation", _route_after_report, {"result_assembly": "result_assembly", "end": END})
    g.add_edge("result_assembly", END)

    return g.compile()


def execute_brahma_workflow(initial_state: BrahmaState, registry: NodeHandlers) -> BrahmaState:
    """Invoke the compiled LangGraph workflow with bounded recursion limit and clean finalization."""
    state: BrahmaState = {
        "workflow_version": BRAHMA_VERSION,
        "completed_nodes": [],
        "reused_nodes": [],
        "failed_nodes": [],
        "skipped_nodes": [],
        "pending_nodes": list(STAGE_ORDER),
        "stage_fingerprints": {},
        "stage_statuses": {},
        "stage_outputs": {},
        "stage_timings_ms": {},
        "stage_cache_decisions": {},
        "stage_methods": {},
        "retry_counts": {},
        "ocr_run_ids": {},
        "intelligence_run_ids": {},
        "warnings": [],
        "errors": [],
        "aws_cost_usd": "0.000000",
        "started_at": _utcnow_iso(),
        **initial_state,
    }
    compiled = build_brahma_graph(registry)
    final_state: BrahmaState = compiled.invoke(state, config={"recursion_limit": RECURSION_LIMIT})
    if not final_state.get("final_status"):
        if final_state.get("cancel_requested"):
            final_state["final_status"] = "CANCELLED"
        elif final_state.get("pause_requested"):
            final_state["final_status"] = "PAUSED"
        elif final_state.get("failed_nodes"):
            final_state["final_status"] = "PARTIAL" if final_state.get("completed_nodes") else "FAILED"
        elif final_state.get("blocked_reason"):
            final_state["final_status"] = "BLOCKED"
        else:
            final_state["final_status"] = "COMPLETED"
    final_state["completed_at"] = _utcnow_iso()
    return final_state

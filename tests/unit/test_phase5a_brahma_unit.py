"""Phase 5A unit tests: real LangGraph StateGraph routing, retries, pause/cancel, empty/single doc, fallback."""

from __future__ import annotations

from core.brahma.contracts import compute_stage_fingerprint, downstream_stages
from core.brahma.graph import NodeHandlers, execute_brahma_workflow


def test_brahma_empty_case_routes_to_blocked():
    def _preflight(_s):
        return {
            "stage_status": "COMPLETED",
            "state_patch": {"selected_document_ids": [], "final_status": "BLOCKED", "blocked_reason": "No documents."},
        }

    res = execute_brahma_workflow({"investigation_case_id": "c-empty"}, NodeHandlers(handlers={"preflight": _preflight}))
    assert res["final_status"] == "BLOCKED"
    assert "ocr_coordinator" not in res["completed_nodes"]


def test_brahma_single_document_skips_cross_document_reasoning():
    executed: list[str] = []

    def _mk(name: str):
        def _fn(_s):
            executed.append(name)
            patch = {}
            if name == "preflight":
                patch = {"selected_document_ids": ["d1"]}
            elif name == "integrity_validation":
                patch = {"eligible_document_ids": ["d1"]}
            elif name == "ocr_coordinator":
                patch = {"ocr_run_ids": {"d1": "o1"}}
            elif name == "document_intelligence":
                patch = {"intelligence_run_ids": {"d1": "i1"}}
            return {"stage_status": "COMPLETED", "state_patch": patch}

        return _fn

    handlers = NodeHandlers(
        handlers={
            st: _mk(st)
            for st in (
                "preflight",
                "integrity_validation",
                "ocr_coordinator",
                "document_intelligence",
                "entity_intelligence",
                "knowledge_graph",
                "cross_document_reasoning",
                "temporal_reasoning",
                "evidence_completeness_gate",
                "result_assembly",
            )
        }
    )
    res = execute_brahma_workflow({"investigation_case_id": "c-1doc"}, handlers)
    assert res["final_status"] == "COMPLETED"
    assert "cross_document_reasoning" not in executed
    assert "temporal_reasoning" in executed


def test_brahma_bounded_retry_recovers_transient_failure():
    calls = {"n": 0}

    def _flaky(_s):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("transient")
        return {"stage_status": "COMPLETED", "state_patch": {"selected_document_ids": []}}

    res = execute_brahma_workflow({"investigation_case_id": "c-retry"}, NodeHandlers(handlers={"preflight": _flaky}, max_retries=1))
    assert calls["n"] == 2
    assert res["stage_statuses"]["preflight"] == "COMPLETED"


def test_brahma_cancel_and_pause_boundaries():
    res_cancel = execute_brahma_workflow(
        {"investigation_case_id": "c-can", "workflow_run_id": "r1"},
        NodeHandlers(control_check=lambda _rid: {"cancel_requested": True, "pause_requested": False}),
    )
    assert res_cancel["final_status"] == "CANCELLED"

    res_pause = execute_brahma_workflow(
        {"investigation_case_id": "c-pau", "workflow_run_id": "r2"},
        NodeHandlers(control_check=lambda _rid: {"cancel_requested": False, "pause_requested": True}),
    )
    assert res_pause["final_status"] == "PAUSED"
    assert res_pause["resume_from_stage"] == "preflight"


def test_downstream_invalidation_and_fingerprints():
    ds = downstream_stages("document_intelligence")
    assert {"entity_intelligence", "knowledge_graph", "cross_document_reasoning", "temporal_reasoning", "result_assembly"}.issubset(ds)
    fp1 = compute_stage_fingerprint("entity_intelligence", {"a": 1})
    fp2 = compute_stage_fingerprint("entity_intelligence", {"a": 2})
    assert fp1 != fp2

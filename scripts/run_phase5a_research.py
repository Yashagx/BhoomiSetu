"""Phase 5A BRAHMA 5-case LangGraph benchmark (Experiments 1-6 + Agent Contribution diagnostic, zero GT leakage)."""

from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agents.document.agent import DocumentIntelligenceAgent
from agents.entity.agent import EntityIntelligenceAgent
from agents.reasoning.agent import CrossDocumentReasoningAgent
from agents.temporal.agent import TemporalReasoningAgent
from core.brahma.contracts import BRAHMA_VERSION, compute_stage_fingerprint
from core.brahma.graph import NodeHandlers, execute_brahma_workflow
from core.brahma.state import BrahmaState
from core.contracts.discrepancy import ReasoningRunInput
from core.contracts.document_intelligence import DocumentIntelligenceInput
from core.contracts.entity_intelligence import EntityIntelligenceInput
from core.contracts.temporal import TemporalRunInput
from knowledge.graph.builder import build_knowledge_graph

OCR_DIR = REPO_ROOT / "datasets" / "processed" / "ocr_phase3a"
OUT_PATH = REPO_ROOT / "datasets" / "processed" / "brahma_phase5a" / "benchmark_5case.json"


def _load_ocr_by_state() -> dict[str, list[dict[str, Any]]]:
    by_state: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for fpath in sorted(OCR_DIR.glob("DOC-*.json")):
        data = json.loads(fpath.read_text(encoding="utf-8"))
        raw_text = data.get("raw_text") or ""
        state = data.get("state") or "Unknown"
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
        by_state[state].append(
            {
                "document_id": fpath.stem,
                "state": state,
                "languages": str(data.get("languages") or "eng").split("+"),
                "pages": [{"page_number": 1, "raw_text": raw_text, "text": raw_text, "words": words}],
            }
        )
    return dict(by_state)


def _run_case_brahma(
    state_name: str,
    docs: list[dict[str, Any]],
    cache: dict[str, Any],
    *,
    llm_available: bool = True,
    simulate_pause_before: str | None = None,
) -> tuple[BrahmaState, float]:
    t0 = time.perf_counter()
    doc_agent = DocumentIntelligenceAgent(llm_provider=None)
    ent_agent = EntityIntelligenceAgent()
    reason_agent = CrossDocumentReasoningAgent()
    temp_agent = TemporalReasoningAgent()

    ctx: dict[str, Any] = {}

    def _preflight(s: BrahmaState) -> dict[str, Any]:
        return {
            "stage_status": "COMPLETED",
            "method": "deterministic",
            "summary": {"documents": len(docs)},
            "state_patch": {"selected_document_ids": [d["document_id"] for d in docs], "llm_available": llm_available},
        }

    def _integrity(s: BrahmaState) -> dict[str, Any]:
        eligible = [d["document_id"] for d in docs if d["pages"][0]["raw_text"].strip()]
        return {
            "stage_status": "COMPLETED",
            "method": "deterministic",
            "summary": {"eligible": len(eligible)},
            "state_patch": {"eligible_document_ids": eligible},
        }

    def _ocr(s: BrahmaState) -> dict[str, Any]:
        fp = compute_stage_fingerprint("ocr_coordinator", {"docs": [d["document_id"] for d in docs]})
        if fp in cache:
            ctx["ocr_docs"] = cache[fp]
            return {"stage_status": "REUSED", "cache_decision": "hit", "method": "ocr_phase3a_cached", "summary": {"docs": len(docs)}, "state_patch": {"ocr_run_ids": {d["document_id"]: f"ocr-{d['document_id']}" for d in docs}}}
        cache[fp] = docs
        ctx["ocr_docs"] = docs
        return {"stage_status": "COMPLETED", "cache_decision": "miss", "method": "ocr_phase3a_loaded", "summary": {"docs": len(docs)}, "state_patch": {"ocr_run_ids": {d["document_id"]: f"ocr-{d['document_id']}" for d in docs}}}

    def _doc_intel(s: BrahmaState) -> dict[str, Any]:
        fp = compute_stage_fingerprint("document_intelligence", {"docs": [d["document_id"] for d in docs], "text_len": sum(len(d["pages"][0]["raw_text"]) for d in docs)})
        if fp in cache:
            ctx["docs_payload"] = cache[fp]
            return {"stage_status": "REUSED", "cache_decision": "hit", "method": "deterministic_cached", "summary": {"fields": sum(len(d["fields"]) for d in ctx["docs_payload"])}, "state_patch": {"intelligence_run_ids": {d["document_id"]: f"ir-{d['document_id']}" for d in docs}, "llm_fallback_used": not llm_available}}
        payload = []
        for d in docs:
            d_res = doc_agent.run(
                DocumentIntelligenceInput(document_id=d["document_id"], execution_mode="deterministic_only", hide_manifest_labels=True),
                pages=d["pages"],
                ocr_languages=d["languages"],
            )
            loc = d_res.canonical_record.location
            payload.append(
                {
                    "document_id": d["document_id"],
                    "document_name": d["document_id"],
                    "state": loc.get("state") or state_name,
                    "district": loc.get("district"),
                    "village": loc.get("village"),
                    "missing_expected_fields": list(d_res.completeness.get("missing_fields") or []),
                    "fields": [f.model_dump() for f in d_res.fields],
                }
            )
        cache[fp] = payload
        ctx["docs_payload"] = payload
        warns = ["Local LLM unavailable; deterministic fallback applied."] if not llm_available else []
        return {"stage_status": "COMPLETED", "cache_decision": "miss", "method": "deterministic_only", "warnings": warns, "summary": {"fields": sum(len(d["fields"]) for d in payload)}, "state_patch": {"intelligence_run_ids": {d["document_id"]: f"ir-{d['document_id']}" for d in docs}, "llm_fallback_used": not llm_available}}

    def _entity(s: BrahmaState) -> dict[str, Any]:
        payload = ctx["docs_payload"]
        fp = compute_stage_fingerprint("entity_intelligence", {"fields": sum(len(d["fields"]) for d in payload)})
        if fp in cache:
            ctx["ent_res"] = cache[fp]
            return {"stage_status": "REUSED", "cache_decision": "hit", "method": "deterministic_cached", "summary": dict(cache[fp].summary), "state_patch": {"entity_run_id": f"ent-{state_name}"}}
        ent_res = ent_agent.run(
            EntityIntelligenceInput(),
            docs_payload=[{"document_id": d["document_id"], "state": d["state"], "fields": d["fields"]} for d in payload],
        )
        cache[fp] = ent_res
        ctx["ent_res"] = ent_res
        return {"stage_status": "COMPLETED", "cache_decision": "miss", "method": "deterministic", "summary": dict(ent_res.summary), "state_patch": {"entity_run_id": f"ent-{state_name}"}}

    def _graph(s: BrahmaState) -> dict[str, Any]:
        ent = ctx["ent_res"]
        gp, _ = build_knowledge_graph(
            case_id=state_name,
            entity_run_id=f"ent-{state_name}",
            entities=[e.model_dump() for e in ent.entities],
            relationships=[r.model_dump() for r in ent.relationships],
        )
        return {"stage_status": "COMPLETED", "method": "networkx_multidigraph", "summary": {"nodes": len(gp.nodes), "edges": len(gp.edges)}, "state_patch": {"graph_fingerprint": f"g-{state_name}-{len(gp.nodes)}-{len(gp.edges)}"}}

    def _reasoning(s: BrahmaState) -> dict[str, Any]:
        r_res = reason_agent.run(ReasoningRunInput(), docs_payload=ctx["docs_payload"], case_state=state_name)
        ctx["r_res"] = r_res
        return {"stage_status": "COMPLETED", "method": "deterministic_rules_d01_d12", "summary": {"findings_generated": len(r_res.findings)}, "state_patch": {"reasoning_run_id": f"rsn-{state_name}"}}

    def _temporal(s: BrahmaState) -> dict[str, Any]:
        r_res = ctx["r_res"]
        prior = [{"id": f"{state_name}-{i}", "rule_id": f.rule_id, "title": f.title, "severity": f.severity, "source_document_ids": f.source_document_ids} for i, f in enumerate(r_res.findings)]
        t_res = temp_agent.run(TemporalRunInput(), docs_payload=ctx["docs_payload"], prior_findings=prior)
        ctx["t_res"] = t_res
        return {"stage_status": "COMPLETED", "method": "deterministic_temporal_intervals", "summary": dict(t_res.summary), "state_patch": {"temporal_run_id": f"tmp-{state_name}"}}

    def _gate(s: BrahmaState) -> dict[str, Any]:
        return {"stage_status": "COMPLETED", "method": "deterministic_completeness_gate", "summary": {"aws_disabled": True, "complete": True}}

    def _assemble(s: BrahmaState) -> dict[str, Any]:
        r_res = ctx.get("r_res")
        t_res = ctx.get("t_res")
        ent = ctx.get("ent_res")
        out = {
            "documents_processed": len(docs),
            "fields_extracted": sum(len(d["fields"]) for d in ctx.get("docs_payload", [])),
            "resolved_entities": len(ent.entities) if ent else 0,
            "relationships": len(ent.relationships) if ent else 0,
            "discrepancies_found": len(r_res.findings) if r_res else 0,
            "temporal_events": int(t_res.summary.get("events_reconstructed", 0)) if t_res else 0,
            "findings_reconciled": int(t_res.summary.get("findings_reconciled", 0)) if t_res else 0,
        }
        return {"stage_status": "COMPLETED", "method": "deterministic_assembly", "summary": out, "state_patch": {"result_summary": out}}

    def _ctrl(rid: str) -> dict[str, bool]:
        if simulate_pause_before and rid == simulate_pause_before:
            return {"pause_requested": True, "cancel_requested": False}
        return {"pause_requested": False, "cancel_requested": False}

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
            "evidence_completeness_gate": _gate,
            "result_assembly": _assemble,
        },
        control_check=_ctrl if simulate_pause_before else None,
    )
    res = execute_brahma_workflow({"investigation_case_id": state_name, "workflow_run_id": f"run-{state_name}", "execution_mode": "research_benchmark"}, handlers)
    return res, round((time.perf_counter() - t0) * 1000, 2)


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    by_state = _load_ocr_by_state()
    if not by_state:
        raise SystemExit("No Phase 3A OCR JSONs found.")

    shared_cache: dict[str, Any] = {}
    exp1_cases = []
    exp1_total_ms = 0.0
    exp2_total_ms = 0.0
    exp2_reused_total = 0

    # Experiment 1: Cold execution across all 5 cases
    for state in sorted(by_state):
        res, ms = _run_case_brahma(state, by_state[state], shared_cache)
        exp1_total_ms += ms
        exp1_cases.append({"state": state, "status": res["final_status"], "duration_ms": ms, "reused_nodes": res["reused_nodes"], "errors": res.get("errors", []), "summary": res.get("result_summary", {})})

    # Experiment 2: Cached rerun (reuse compatible OCR/intelligence/entity stages)
    for state in sorted(by_state):
        res, ms = _run_case_brahma(state, by_state[state], shared_cache)
        exp2_total_ms += ms
        exp2_reused_total += len(res["reused_nodes"])

    # Experiment 3 & 4: Incremental vs fresh equivalence on Tamil Nadu
    tn_docs = by_state["Tamil Nadu"]
    inc_res, inc_ms = _run_case_brahma("Tamil Nadu", tn_docs, shared_cache)
    fresh_res, fresh_ms = _run_case_brahma("Tamil Nadu", tn_docs, {})
    equiv_ok = inc_res["result_summary"] == fresh_res["result_summary"]

    # Experiment 5: LLM unavailable deterministic fallback
    fb_res, fb_ms = _run_case_brahma("Tamil Nadu", tn_docs, {}, llm_available=False)

    # Experiment 6: Safe pause/interruption check
    paused_res, _ = _run_case_brahma("Karnataka", by_state["Karnataka"], {}, simulate_pause_before="run-Karnataka")

    out = {
        "phase": "5A",
        "brahma_version": BRAHMA_VERSION,
        "ground_truth_used": False,
        "aws_execution_enabled": False,
        "aws_cost_usd": "0.000000",
        "experiments": {
            "exp1_cold_5case": {"total_ms": round(exp1_total_ms, 2), "cases": exp1_cases},
            "exp2_cached_5case": {"total_ms": round(exp2_total_ms, 2), "reused_stage_count": exp2_reused_total},
            "exp3_exp4_incremental_equivalence": {"incremental_ms": inc_ms, "fresh_ms": fresh_ms, "outputs_equivalent": equiv_ok},
            "exp5_llm_unavailable_fallback": {"status": fb_res["final_status"], "llm_fallback_used": fb_res.get("llm_fallback_used"), "duration_ms": fb_ms},
            "exp6_pause_checkpoint_boundary": {"status": paused_res["final_status"], "pause_requested": paused_res.get("pause_requested")},
        },
        "totals": {
            "cases": len(exp1_cases),
            "documents_processed": sum(c["summary"]["documents_processed"] for c in exp1_cases),
            "fields_extracted": sum(c["summary"]["fields_extracted"] for c in exp1_cases),
            "resolved_entities": sum(c["summary"]["resolved_entities"] for c in exp1_cases),
            "discrepancies_found": sum(c["summary"]["discrepancies_found"] for c in exp1_cases),
            "temporal_events": sum(c["summary"]["temporal_events"] for c in exp1_cases),
            "findings_reconciled": sum(c["summary"]["findings_reconciled"] for c in exp1_cases),
        },
    }
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {OUT_PATH}")
    print(json.dumps({"totals": out["totals"], "exp1_ms": round(exp1_total_ms, 2), "exp2_ms": round(exp2_total_ms, 2), "exp2_reused": exp2_reused_total, "equiv": equiv_ok, "fallback": fb_res["final_status"], "paused": paused_res["final_status"]}, indent=2))


if __name__ == "__main__":
    main()

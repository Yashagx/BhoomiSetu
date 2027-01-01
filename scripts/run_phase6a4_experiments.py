"""Phase 6A.4 Reproducible Experiment Runner.

Executes real M1, M4-M8 progressive comparisons, A1-A8 ablations, cache vs. fresh
performance checks, controlled labelled scoring validation, and error taxonomy analysis.
Writes machine-readable artifacts under datasets/processed/experiments_phase6a4/.
Never fabricates ground-truth labels or real-world accuracy percentages.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.db.experiment_service import load_ocr_docs_by_case
from eval.experiments import (
    ABLATION_REGISTRY,
    METHOD_REGISTRY,
    ExperimentRunner,
    build_agent_contributions,
    build_experiment_configuration,
    compare_method_results,
    compute_descriptive_stats,
    summarize_errors,
)
from eval.experiments.adapters import (
    check_llamacpp_available,
    run_deterministic_pipeline_method,
    run_llm_baseline,
)
from eval.metrics import run_controlled_metric_validation, score_release_against_predictions

OUT_DIR = REPO_ROOT / "datasets" / "processed" / "experiments_phase6a4"


def _write_json(name: str, payload: dict[str, Any]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _run_controlled_scoring_fixture() -> dict[str, Any]:
    """Isolated independently specified synthetic fixture verifying real scoring pipeline."""
    gt_snapshot = {
        "documents": [
            {
                "document_id": "SYN-DOC-1",
                "ocr_transcription": "Survey No 125 owner Ramesh Kumar extent 2.5 acre",
                "classification_data": {"document_type": "patta"},
                "fields_data": [
                    {"field_name": "survey_number", "value": "125"},
                    {"field_name": "owner_name", "value": "Ramesh Kumar"},
                ],
                "regions_data": [{"field_name": "survey_number", "bbox": [10, 10, 50, 30]}],
            },
            {
                "document_id": "SYN-DOC-2",
                "ocr_transcription": "Survey No 125 owner Ramesh Kumar extent 2.0 acre",
                "classification_data": {"document_type": "sale_deed"},
                "fields_data": [{"field_name": "survey_number", "value": "125"}],
                "regions_data": [],
            },
        ],
        "comparisons": [
            {"doc_a_id": "SYN-DOC-1", "doc_b_id": "SYN-DOC-2", "label": "DISCREPANCY"},
        ],
        "same_entity_pairs": [["E1", "E2"]],
        "relationships": [["E1", "CLAIMED_OWNER_OF", "P1"]],
        "temporal_orders": [{"a": "EV1", "b": "EV2", "relation": "BEFORE"}],
        "critic_verdicts": {"F1": "SUPPORTED_WITH_QUALIFICATIONS"},
    }
    pred_snapshot = {
        "documents": [
            {
                "document_id": "SYN-DOC-1",
                "ocr_text": "Survey No 125 owner Ramesh Kumar extent 2.5 acre",
                "document_type": "patta",
                "fields": [
                    {"field_name": "survey_number", "normalized_value": "125", "bbox": [10, 10, 50, 30]},
                    {"field_name": "owner_name", "normalized_value": "Ramesh Kumar"},
                ],
            },
            {
                "document_id": "SYN-DOC-2",
                "ocr_text": "Survey No 125 owner Ramesh Kumar extent 2.0 acre",
                "document_type": "sale_deed",
                "fields": [{"field_name": "survey_number", "normalized_value": "125"}],
            },
        ],
        "discrepancies": [{"doc_a_id": "SYN-DOC-1", "doc_b_id": "SYN-DOC-2"}],
        "same_entity_pairs": [["E1", "E2"]],
        "relationships": [["E1", "CLAIMED_OWNER_OF", "P1"]],
        "temporal_orders": [{"a": "EV1", "b": "EV2", "relation": "BEFORE"}],
        "critic_verdicts": {"F1": "SUPPORTED_WITH_QUALIFICATIONS"},
    }
    metric_val = run_controlled_metric_validation()
    scoring_val = score_release_against_predictions(gt_snapshot, pred_snapshot)
    return {
        "label": "CONTROLLED_SYNTHETIC_FIXTURE_ONLY",
        "warning": "These scores verify scoring pipeline correctness ONLY and do NOT represent real-world land-record accuracy.",
        "metric_formula_validation": metric_val,
        "end_to_end_scoring_check": scoring_val,
    }


def main() -> None:
    t0 = time.perf_counter()
    docs_by_case, doc_texts = load_ocr_docs_by_case()
    llm_up = check_llamacpp_available()
    model_path = Path(r"D:\BhoomiSetu\Models\Qwen3\Qwen3-0.6B-Q4_K_M.gguf")

    cfg = build_experiment_configuration(
        method_ids=["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"],
        ablation_ids=list(ABLATION_REGISTRY.keys()),
        eligible_cases=list(docs_by_case.keys()),
        doc_texts=doc_texts,
        execution_mode="hybrid_with_local_llm" if llm_up else "deterministic_only",
        cache_policy="use_cache",
        model_name="Qwen3-0.6B-Q4_K_M.gguf" if model_path.is_file() else None,
        model_path=model_path if model_path.is_file() else None,
        include_model_hash=False,
    )

    # 1. Deterministic progressive comparison (M1, M4-M8) across all 25 documents
    runner = ExperimentRunner()
    prog_results, _ = runner.run_methods(
        docs_by_case=docs_by_case,
        method_ids=["M1", "M4", "M5", "M6", "M7", "M8"],
        use_cache=True,
    )

    # 2. Local LLM pilot (1 doc per state) if llama.cpp server is running
    llm_results: list[dict[str, Any]] = []
    if llm_up:
        pilot_docs = {state: [ds[0]] for state, ds in sorted(docs_by_case.items()) if ds}
        m2_res, _ = run_llm_baseline(
            method_id="M2",
            method_name=METHOD_REGISTRY["M2"].name,
            docs_by_case=pilot_docs,
            structured=False,
            max_tokens=220,
            timeout=45.0,
        )
        m3_res, _ = run_llm_baseline(
            method_id="M3",
            method_name=METHOD_REGISTRY["M3"].name,
            docs_by_case=pilot_docs,
            structured=True,
            max_tokens=220,
            timeout=45.0,
        )
        llm_results = [m2_res.model_dump(), m3_res.model_dump()]

    # 3. Ablation suite (A1-A8) across all 25 documents
    ab_results, _ = runner.run_methods(
        docs_by_case=docs_by_case,
        method_ids=[],
        ablation_ids=list(ABLATION_REGISTRY.keys()),
        use_cache=True,
    )

    # 4. Cache vs. Fresh performance comparison on M8 (all 25 documents)
    fresh_m8 = run_deterministic_pipeline_method(
        method_id="M8_FRESH",
        method_name="BRAHMA Fresh (No Cache)",
        docs_by_case=docs_by_case,
        use_cache=False,
    )
    shared_cache: dict[str, Any] = {}
    warm_m8 = run_deterministic_pipeline_method(
        method_id="M8_WARM_SEED",
        method_name="BRAHMA Warm Seed",
        docs_by_case=docs_by_case,
        use_cache=True,
        stage_cache=shared_cache,
    )
    cached_m8 = run_deterministic_pipeline_method(
        method_id="M8_CACHED",
        method_name="BRAHMA Cached Repeat",
        docs_by_case=docs_by_case,
        use_cache=True,
        stage_cache=shared_cache,
    )
    outputs_equivalent = (
        fresh_m8.metrics.get("total_fields") == cached_m8.metrics.get("total_fields")
        and fresh_m8.metrics.get("resolved_entities") == cached_m8.metrics.get("resolved_entities")
        and fresh_m8.metrics.get("discrepancy_findings") == cached_m8.metrics.get("discrepancy_findings")
        and fresh_m8.metrics.get("temporal_events") == cached_m8.metrics.get("temporal_events")
    )

    by_id = {r.method_id: r for r in prog_results}
    paired = []
    for a_id, b_id in [("M1", "M4"), ("M4", "M5"), ("M5", "M6"), ("M6", "M7"), ("M7", "M8"), ("M1", "M8")]:
        if a_id in by_id and b_id in by_id:
            paired.append(compare_method_results(by_id[a_id], by_id[b_id]))

    all_errors = [e for r in (*prog_results, *ab_results) for e in r.errors]
    contribs = [c.model_dump() for c in build_agent_contributions([*prog_results, *ab_results])]

    _write_json(
        "experiment_manifest.json",
        {
            "generated_at": datetime.now(UTC).isoformat(),
            "configuration": cfg.model_dump(),
            "local_llm_available": llm_up,
            "genuine_reference_documents": 0,
            "frozen_ground_truth_releases": 0,
            "dataset_partition": "exposed_development_diagnostic",
            "total_wall_ms": round((time.perf_counter() - t0) * 1000, 2),
        },
    )
    _write_json(
        "method_comparison.json",
        {
            "reference_metrics_status": "AWAITING_REFERENCE_DATA",
            "deterministic_methods": [r.model_dump() for r in prog_results],
            "local_llm_pilot_5doc": llm_results,
            "paired_comparisons": paired,
            "agent_contributions": contribs,
        },
    )
    _write_json(
        "ablation_results.json",
        {
            "reference_method": "M8",
            "reference_metrics_status": "AWAITING_REFERENCE_DATA",
            "ablations": [r.model_dump() for r in ab_results],
        },
    )
    _write_json(
        "performance_results.json",
        {
            "m8_fresh_latency_ms": fresh_m8.latency_ms,
            "m8_warm_seed_latency_ms": warm_m8.latency_ms,
            "m8_cached_latency_ms": cached_m8.latency_ms,
            "speedup_factor": round(fresh_m8.latency_ms / max(0.01, cached_m8.latency_ms), 2),
            "outputs_equivalent": outputs_equivalent,
            "cache_hits": cached_m8.metrics.get("cache_hits"),
            "cache_misses": cached_m8.metrics.get("cache_misses"),
            "method_latency_stats": compute_descriptive_stats([r.latency_ms for r in prog_results]),
            "ablation_latency_stats": compute_descriptive_stats([r.latency_ms for r in ab_results]),
        },
    )
    _write_json("controlled_validation.json", _run_controlled_scoring_fixture())
    _write_json(
        "error_analysis.json",
        {
            "summary": summarize_errors(all_errors),
            "errors": [e.model_dump() for e in all_errors],
        },
    )
    print(f"PHASE_6A4_EXPERIMENTS_DONE llm_up={llm_up} fresh_ms={fresh_m8.latency_ms} cached_ms={cached_m8.latency_ms} equiv={outputs_equivalent} errors={len(all_errors)}")


if __name__ == "__main__":
    main()

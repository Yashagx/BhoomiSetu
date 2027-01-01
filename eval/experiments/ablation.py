"""One-component-at-a-time agent ablation runner (A1-A8)."""

from __future__ import annotations

from typing import Any

from eval.experiments.adapters import run_deterministic_pipeline_method
from eval.experiments.contracts import ExperimentMethodResult
from eval.experiments.registry import ABLATION_REGISTRY


def run_ablation_suite(
    *,
    docs_by_case: dict[str, list[dict[str, Any]]],
    ablation_ids: list[str] | None = None,
    cached_m3_outputs: dict[str, dict[str, Any]] | None = None,
) -> list[ExperimentMethodResult]:
    selected = [a.upper() for a in (ablation_ids or list(ABLATION_REGISTRY.keys()))]
    results: list[ExperimentMethodResult] = []
    shared_cache: dict[str, Any] = {}
    for aid in selected:
        spec = ABLATION_REGISTRY.get(aid)
        if spec is None:
            continue
        dis = set(spec.disabled_components)
        res = run_deterministic_pipeline_method(
            method_id=aid,
            method_name=spec.name,
            docs_by_case=docs_by_case,
            enable_det_extraction="deterministic_extraction" not in dis,
            enable_entity="entity_resolution" not in dis,
            enable_graph="knowledge_graph" not in dis,
            enable_reasoning=True,
            enable_temporal="temporal_reasoning" not in dis,
            enable_critic="verification_critic" not in dis,
            enable_correction="bounded_correction" not in dis,
            enable_report="report_generation" not in dis,
            use_cache="cache" not in dis,
            cached_m3_outputs=cached_m3_outputs if "local_llm" not in dis else None,
            stage_cache=shared_cache if "cache" not in dis else None,
            is_ablation=True,
            removed_component=spec.removed_component,
        )
        results.append(res)
    return results

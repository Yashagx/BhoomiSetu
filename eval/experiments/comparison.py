"""Paired method comparison and Agent Contribution Record synthesis."""

from __future__ import annotations

from typing import Any

from eval.experiments.contracts import AgentContributionRecord, ExperimentMethodResult


def compare_method_results(a: ExperimentMethodResult, b: ExperimentMethodResult) -> dict[str, Any]:
    same_population = (a.input_documents == b.input_documents) and (a.processed_documents == b.processed_documents)
    keys = [
        "total_fields",
        "supported_fields",
        "resolved_entities",
        "relationships",
        "graph_nodes",
        "graph_edges",
        "discrepancy_findings",
        "temporal_events",
        "contextualized_findings",
        "critic_qualified_or_contextualized",
        "critic_insufficient_evidence",
        "critic_human_review_required",
        "reports_generated",
    ]
    deltas: dict[str, int | float | None] = {}
    for k in keys:
        va = a.metrics.get(k)
        vb = b.metrics.get(k)
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            deltas[k] = round(vb - va, 4)
        else:
            deltas[k] = None
    return {
        "method_a": a.method_id,
        "method_b": b.method_id,
        "comparable_population": same_population,
        "coverage_a": a.input_coverage_ratio,
        "coverage_b": b.input_coverage_ratio,
        "latency_delta_ms": round(b.latency_ms - a.latency_ms, 2),
        "metric_deltas": deltas,
        "reference_metrics_status": "AWAITING_REFERENCE_DATA",
        "note": (
            "Deltas reflect observed pipeline output differences only; not proof of improved accuracy without frozen human ground truth."
        ),
    }


def build_agent_contributions(results: list[ExperimentMethodResult]) -> list[AgentContributionRecord]:
    out: list[AgentContributionRecord] = []
    for r in results:
        out.extend(r.contributions)
    return out

"""Descriptive statistics and error taxonomy aggregation."""

from __future__ import annotations

import statistics
from collections import Counter
from typing import Any

from eval.experiments.contracts import ErrorRecord


def compute_descriptive_stats(values: list[float], *, eligible_denominator: int | None = None) -> dict[str, Any]:
    clean = [float(v) for v in values if v is not None]
    denom = eligible_denominator if eligible_denominator is not None else len(values)
    missing = max(0, denom - len(clean))
    if not clean:
        return {
            "sample_count": 0,
            "eligible_denominator": denom,
            "missing_count": missing,
            "mean": None,
            "median": None,
            "min": None,
            "max": None,
            "stdev": None,
        }
    return {
        "sample_count": len(clean),
        "eligible_denominator": denom,
        "missing_count": missing,
        "mean": round(statistics.fmean(clean), 3),
        "median": round(statistics.median(clean), 3),
        "min": round(min(clean), 3),
        "max": round(max(clean), 3),
        "stdev": round(statistics.stdev(clean), 3) if len(clean) >= 2 else 0.0,
    }


def summarize_errors(errors: list[ErrorRecord]) -> dict[str, Any]:
    by_category = Counter(e.category for e in errors)
    by_agent = Counter(e.agent for e in errors)
    by_method = Counter(e.method_id for e in errors)
    by_state = Counter(e.state or "unspecified" for e in errors)
    by_severity = Counter(e.severity for e in errors)
    technical_count = sum(1 for e in errors if not e.requires_ground_truth)
    gt_needed_count = sum(1 for e in errors if e.requires_ground_truth)
    return {
        "total": len(errors),
        "technical_failures": technical_count,
        "requires_ground_truth_confirmation": gt_needed_count,
        "by_category": dict(by_category.most_common()),
        "by_agent": dict(by_agent.most_common()),
        "by_method": dict(by_method.most_common()),
        "by_state": dict(by_state.most_common()),
        "by_severity": dict(by_severity.most_common()),
    }

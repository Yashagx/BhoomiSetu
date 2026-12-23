"""Versioned deterministic land-acquisition discrepancy rules (D01-D12)."""

from rules.land_acquisition.registry import (
    PREFIX_STATE_CONVENTION,
    RULE_DEFINITIONS,
    evaluate_area_difference,
)

__all__ = ["PREFIX_STATE_CONVENTION", "RULE_DEFINITIONS", "evaluate_area_difference"]

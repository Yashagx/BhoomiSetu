"""Canonical D01-D12 discrepancy rule registry & precision-safe Decimal helpers.

Preserves approved taxonomy IDs (D04=land extent, D08=missing evidence, D11=cross-jurisdiction
reference anomaly, D12=temporal review candidate). Never hardcodes dataset filenames or IDs.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from core.contracts.document_intelligence import STANDARD_SQM_CONVERSIONS

# Generic synthetic research convention mapping 2-letter record prefixes to state names
PREFIX_STATE_CONVENTION: dict[str, str] = {
    "TN": "Tamil Nadu",
    "KA": "Karnataka",
    "MH": "Maharashtra",
    "TG": "Telangana",
    "TS": "Telangana",
    "WB": "West Bengal",
}

RULE_DEFINITIONS: dict[str, dict[str, str]] = {
    "D01": {"name": "person_name_inconsistency", "title": "Person Name Variation / Inconsistency", "category": "IDENTITY"},
    "D02": {"name": "parent_family_inconsistency", "title": "Parent / Family Reference Inconsistency", "category": "IDENTITY"},
    "D03": {"name": "parcel_identifier_inconsistency", "title": "Parcel Identifier Inconsistency", "category": "PARCEL"},
    "D04": {"name": "land_extent_inconsistency", "title": "Potential Land Extent Difference", "category": "MEASUREMENT"},
    "D05": {"name": "claimed_landholder_inconsistency", "title": "Differing Landholder Claims on Anchored Parcel", "category": "OWNERSHIP_CLAIM"},
    "D06": {"name": "geographical_reference_inconsistency", "title": "Geographical Reference Inconsistency", "category": "LOCATION"},
    "D07": {"name": "document_reference_inconsistency", "title": "Document Reference Inconsistency", "category": "REFERENCE"},
    "D08": {"name": "missing_supporting_evidence", "title": "Missing Supporting Evidence / Field", "category": "COMPLETENESS"},
    "D09": {"name": "transaction_value_inconsistency", "title": "Transaction / Monetary Value Difference", "category": "TRANSACTION"},
    "D10": {"name": "document_duplication_conflict", "title": "Repeated Reference with Conflicting Details", "category": "DUPLICATION"},
    "D11": {"name": "cross_jurisdiction_reference_anomaly", "title": "Cross-Jurisdiction Reference Prefix Anomaly", "category": "JURISDICTION"},
    "D12": {"name": "temporal_review_candidate", "title": "Temporal / Chronological Review Required", "category": "TEMPORAL"},
}


def parse_decimal_area(raw_value: str | None, unit: str | None) -> tuple[Decimal | None, str | None, str]:
    """Convert raw numeric value + unit to exact sq.m. using Decimal. Leaves regional units unconverted."""
    if not raw_value:
        return None, unit, "MISSING_VALUE"
    parts = str(raw_value).strip().split()
    num_str = parts[0].replace(",", "")
    unit_use = (unit or (parts[1] if len(parts) > 1 else "")).strip()
    try:
        qty = Decimal(num_str)
    except (InvalidOperation, ValueError):
        return None, unit_use or None, "UNPARSEABLE_NUMERIC"
    if not unit_use:
        return None, None, "MISSING_UNIT"
    key = unit_use.lower()
    if key in STANDARD_SQM_CONVERSIONS:
        factor, _rule = STANDARD_SQM_CONVERSIONS[key]
        return (qty * factor).quantize(Decimal("0.01")), unit_use, "NORMALIZED_STANDARD"
    return None, unit_use, "UNKNOWN_OR_REGIONAL_UNIT"


def evaluate_area_difference(
    sqm_a: Decimal,
    sqm_b: Decimal,
    *,
    rounding_tolerance_pct: float = 1.0,
    rounding_tolerance_sqm: float = 10.0,
) -> dict[str, Any]:
    """Precision-safe comparison with explicit denominator = max(sqm_a, sqm_b)."""
    diff = abs(sqm_a - sqm_b).quantize(Decimal("0.01"))
    denom = max(sqm_a, sqm_b)
    pct = (diff / denom * Decimal(100)).quantize(Decimal("0.01")) if denom > 0 else Decimal(0)

    if diff == 0:
        outcome = "EXACT_OR_CONVERTED_EQUIVALENCE"
    elif float(diff) <= rounding_tolerance_sqm or float(pct) <= rounding_tolerance_pct:
        outcome = "PLAUSIBLE_ROUNDING_DIFFERENCE"
    else:
        outcome = "POTENTIAL_MATERIAL_DIFFERENCE"

    return {
        "normalized_a_sqm": format(sqm_a, "f"),
        "normalized_b_sqm": format(sqm_b, "f"),
        "absolute_difference_sqm": format(diff, "f"),
        "percentage_difference": format(pct, "f"),
        "percentage_denominator": "max(normalized_a_sqm, normalized_b_sqm)",
        "rounding_tolerance_pct": rounding_tolerance_pct,
        "rounding_tolerance_sqm": rounding_tolerance_sqm,
        "outcome": outcome,
        "tolerance_note": "Research assumption pending domain calibration.",
    }

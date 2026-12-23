"""Multilingual text, Indian number, date, survey-ID & Decimal land-area normalization."""

from __future__ import annotations

import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel

# Indic Unicode digit blocks -> ASCII digits
_INDIC_DIGIT_TABLES: list[int] = [
    0x0966,  # Devanagari (Hindi / Marathi)
    0x09E6,  # Bengali
    0x0BE6,  # Tamil
    0x0C66,  # Telugu
    0x0CE6,  # Kannada
]
_DIGIT_TRANS = str.maketrans(
    {
        chr(base + i): str(i)
        for base in _INDIC_DIGIT_TABLES
        for i in range(10)
    }
)


def normalize_unicode_text(raw: str) -> str:
    """Apply NFC Unicode normalization and collapse whitespace while preserving Indic scripts."""
    nfc = unicodedata.normalize("NFC", raw)
    return re.sub(r"\s+", " ", nfc).strip()


def normalize_punctuation(raw: str) -> str:
    """Normalize common dash/quote variants without transliterating scripts."""
    text = normalize_unicode_text(raw)
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    return text


def normalize_indic_digits(raw: str) -> str:
    """Convert Devanagari/Bengali/Tamil/Telugu/Kannada digits to ASCII digits (non-destructive)."""
    return raw.translate(_DIGIT_TRANS)


def parse_indian_number(raw: str) -> Decimal | None:
    """Parse Indian-formatted numbers like '1,80,00,000', 'Rs. 3,840', or '₹ 1,20,500.50'."""
    if not raw or not raw.strip():
        return None
    cleaned = normalize_indic_digits(raw)
    cleaned = re.sub(r"(?i)\b(?:rs\.?|inr)(?=\s|$|\d)|₹", "", cleaned).strip()
    cleaned = cleaned.replace(",", "").replace(" ", "")
    if not re.fullmatch(r"[+-]?\d+(\.\d+)?", cleaned):
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def normalize_survey_identifier(raw: str) -> str:
    """Standardize whitespace and slash/dash spacing in survey/subdivision identifiers."""
    text = normalize_punctuation(normalize_indic_digits(raw)).upper()
    text = re.sub(r"\s*/\s*", "/", text)
    text = re.sub(r"\s*-\s*", "-", text)
    return re.sub(r"\s+", " ", text).strip()


class DateNormalizationResult(BaseModel):
    raw_value: str
    normalized_iso: str | None = None
    status: Literal["normalized", "ambiguous", "invalid"]
    uncertainty_note: str | None = None


def normalize_date_string(raw: str) -> DateNormalizationResult:
    """Normalize explicit DD.MM.YYYY / DD-MM-YYYY / YYYY-MM-DD dates; flag ambiguous dates."""
    text = normalize_punctuation(normalize_indic_digits(raw))
    m_iso = re.fullmatch(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})", text)
    if m_iso:
        y, mo, d = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return DateNormalizationResult(
                raw_value=raw,
                normalized_iso=f"{y:04d}-{mo:02d}-{d:02d}",
                status="normalized",
            )
        return DateNormalizationResult(raw_value=raw, status="invalid", uncertainty_note="Date out of range.")

    m_dmy = re.fullmatch(r"(\d{1,2})[-./](\d{1,2})[-./](\d{4})", text)
    if m_dmy:
        a, b, y = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        if a > 12 and 1 <= b <= 12 and 1 <= a <= 31:
            return DateNormalizationResult(
                raw_value=raw,
                normalized_iso=f"{y:04d}-{b:02d}-{a:02d}",
                status="normalized",
                uncertainty_note="Parsed unambiguously as DD/MM/YYYY.",
            )
        if b > 12 and 1 <= a <= 12 and 1 <= b <= 31:
            return DateNormalizationResult(
                raw_value=raw,
                normalized_iso=f"{y:04d}-{a:02d}-{b:02d}",
                status="ambiguous",
                uncertainty_note="Value resembles MM/DD/YYYY rather than Indian DD/MM/YYYY convention.",
            )
        if 1 <= a <= 12 and 1 <= b <= 12:
            return DateNormalizationResult(
                raw_value=raw,
                normalized_iso=f"{y:04d}-{b:02d}-{a:02d}",
                status="ambiguous",
                uncertainty_note="Both day and month <= 12; assumed DD/MM/YYYY (Indian convention) — requires review.",
            )
        return DateNormalizationResult(raw_value=raw, status="invalid", uncertainty_note="Date out of range.")

    return DateNormalizationResult(
        raw_value=raw,
        status="invalid",
        uncertainty_note="Unrecognized date format.",
    )


# Exact SI / standard conversion factors to square metres (Decimal-safe)
STANDARD_UNIT_FACTORS_TO_SQM: dict[str, tuple[Decimal, str]] = {
    "sqm": (Decimal(1), "STD-SQM-01"),
    "sq.m": (Decimal(1), "STD-SQM-01"),
    "sq.m.": (Decimal(1), "STD-SQM-01"),
    "m2": (Decimal(1), "STD-SQM-01"),
    "square metre": (Decimal(1), "STD-SQM-01"),
    "square meter": (Decimal(1), "STD-SQM-01"),
    "sqft": (Decimal("0.09290304"), "STD-SQFT-01"),
    "sq.ft": (Decimal("0.09290304"), "STD-SQFT-01"),
    "sq.ft.": (Decimal("0.09290304"), "STD-SQFT-01"),
    "ft2": (Decimal("0.09290304"), "STD-SQFT-01"),
    "square feet": (Decimal("0.09290304"), "STD-SQFT-01"),
    "acre": (Decimal("4046.8564224"), "STD-ACRE-01"),
    "acres": (Decimal("4046.8564224"), "STD-ACRE-01"),
    "ac": (Decimal("4046.8564224"), "STD-ACRE-01"),
    "hectare": (Decimal(10000), "STD-HA-01"),
    "hectares": (Decimal(10000), "STD-HA-01"),
    "ha": (Decimal(10000), "STD-HA-01"),
    "cent": (Decimal("40.468564224"), "STD-CENT-01"),
    "cents": (Decimal("40.468564224"), "STD-CENT-01"),
    "are": (Decimal(100), "STD-ARE-01"),
    "ares": (Decimal(100), "STD-ARE-01"),
}

JURISDICTION_DEPENDENT_UNITS = {"bigha", "katha", "kattha", "guntha", "gunta", "biswa", "kanal", "marla", "ground"}


class AreaConversionResult(BaseModel):
    original_value: str
    original_unit: str | None
    normalized_value: str | None = None
    normalized_unit: str = "sq.m."
    conversion_factor: str | None = None
    conversion_rule_id: str | None = None
    source_basis: str | None = None
    rounding_policy: str = "ROUND_HALF_UP(4 decimal places)"
    status: Literal[
        "converted",
        "ambiguous_regional_unit",
        "unknown_unit",
        "missing_unit",
        "invalid_value",
    ]
    note: str | None = None


def normalize_land_area(
    value: Decimal | str | float,
    unit: str | None,
    *,
    regional_overrides: dict[str, tuple[Decimal, str, str]] | None = None,
    decimal_places: int = 4,
) -> AreaConversionResult:
    """Convert land measurement to square metres using Decimal precision and explicit provenance."""
    raw_val_str = str(value)
    if unit is None or not str(unit).strip():
        return AreaConversionResult(
            original_value=raw_val_str,
            original_unit=None,
            status="missing_unit",
            note="Cannot convert measurement without an explicit unit.",
        )

    unit_clean = normalize_punctuation(str(unit)).lower().strip()
    parsed = parse_indian_number(raw_val_str)
    if parsed is None or parsed < 0:
        return AreaConversionResult(
            original_value=raw_val_str,
            original_unit=unit,
            status="invalid_value",
            note="Value must be a valid non-negative decimal number.",
        )

    quant = Decimal(10) ** (-decimal_places)

    if unit_clean in STANDARD_UNIT_FACTORS_TO_SQM:
        factor, rule_id = STANDARD_UNIT_FACTORS_TO_SQM[unit_clean]
        norm = (parsed * factor).quantize(quant, rounding=ROUND_HALF_UP)
        return AreaConversionResult(
            original_value=raw_val_str,
            original_unit=unit,
            normalized_value=f"{norm}",
            normalized_unit="sq.m.",
            conversion_factor=str(factor),
            conversion_rule_id=rule_id,
            source_basis="Exact international standard SI/imperial definition",
            status="converted",
        )

    if regional_overrides and unit_clean in regional_overrides:
        factor, rule_id, basis = regional_overrides[unit_clean]
        norm = (parsed * factor).quantize(quant, rounding=ROUND_HALF_UP)
        return AreaConversionResult(
            original_value=raw_val_str,
            original_unit=unit,
            normalized_value=f"{norm}",
            normalized_unit="sq.m.",
            conversion_factor=str(factor),
            conversion_rule_id=rule_id,
            source_basis=basis,
            status="converted",
        )

    if unit_clean in JURISDICTION_DEPENDENT_UNITS:
        return AreaConversionResult(
            original_value=raw_val_str,
            original_unit=unit,
            status="ambiguous_regional_unit",
            note=(
                f"Unit '{unit}' varies by Indian state/district. Provide an explicit validated "
                "regional_overrides entry before converting."
            ),
        )

    return AreaConversionResult(
        original_value=raw_val_str,
        original_unit=unit,
        status="unknown_unit",
        note=f"Unrecognized land measurement unit '{unit}'.",
    )

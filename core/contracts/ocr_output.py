"""Typed Phase 3A OCR output contracts, language presets, and normalization/metrics helpers."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

OCRRunStatus = Literal[
    "QUEUED",
    "PROCESSING",
    "COMPLETED",
    "PARTIALLY_COMPLETED",
    "FAILED",
    "CANCELLED",
]

PreprocessingProfile = Literal["minimal", "standard", "scanned_enhanced"]

ExtractionMethod = Literal[
    "tesseract_ocr",
    "embedded_pdf_text",
    "mock_ocr",
    "failed",
]

STATE_LANGUAGE_SUGGESTIONS: dict[str, str] = {
    "Tamil Nadu": "tam+eng",
    "Karnataka": "kan+eng",
    "Maharashtra": "mar+eng",
    "Telangana": "tel+eng",
    "West Bengal": "ben+eng",
}

LANGUAGE_LABELS: dict[str, str] = {
    "eng": "English",
    "tam": "Tamil",
    "kan": "Kannada",
    "mar": "Marathi",
    "tel": "Telugu",
    "ben": "Bengali",
    "hin": "Hindi",
    "osd": "Orientation & Script Detection",
}

_INDIC_DIGIT_MAP = str.maketrans(
    "०१२३४५६७८९"
    "௦௧௨௩௪௫௬௭௮௯"
    "೦೧೨೩೪೫೬೭೮೯"
    "౦౧౨౩౪౫౬౭౮౯"
    "০১২৩৪৫৬৭৮৯",
    "0123456789" * 5,
)

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def normalize_ocr_text(raw: str) -> str:
    """
    Non-destructive text normalization for search/comparison while preserving raw OCR separately.
    Does NOT rewrite O/0, I/1, names, survey numbers, measurements, or dates.
    """
    if not raw:
        return ""
    text = unicodedata.normalize("NFC", raw)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARS_RE.sub("", text)
    text = text.translate(_INDIC_DIGIT_MAP)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line or len(lines) == 1).strip()


def compute_config_fingerprint(
    *,
    source_checksum: str,
    document_version_id: str,
    engine_name: str,
    engine_version: str | None,
    language_configuration: str,
    language_data_fingerprint: str | None,
    preprocessing_profile: str,
    pdf_dpi: int,
) -> str:
    payload = {
        "source_checksum": source_checksum,
        "document_version_id": document_version_id,
        "engine_name": engine_name,
        "engine_version": engine_version or "unknown",
        "language_configuration": language_configuration,
        "language_data_fingerprint": language_data_fingerprint or "unknown",
        "preprocessing_profile": preprocessing_profile,
        "pdf_dpi": pdf_dpi,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def confidence_tier(score: float | None, high_threshold: float = 85.0, medium_threshold: float = 60.0) -> str:
    """Configurable review heuristic (NOT calibrated accuracy)."""
    if score is None or score < 0:
        return "unknown"
    if score >= high_threshold:
        return "high"
    if score >= medium_threshold:
        return "medium"
    return "low"


def summarize_word_confidences(
    words: list[dict[str, Any]],
    *,
    high_threshold: float = 85.0,
    medium_threshold: float = 60.0,
) -> dict[str, Any]:
    """Exclude invalid sentinels (<0) from averages; count review tiers honestly."""
    valid = [float(w["confidence"]) for w in words if w.get("confidence") is not None and float(w["confidence"]) >= 0]
    low = sum(1 for c in valid if c < medium_threshold)
    med = sum(1 for c in valid if medium_threshold <= c < high_threshold)
    high = sum(1 for c in valid if c >= high_threshold)
    avg = round(sum(valid) / len(valid), 2) if valid else None
    return {
        "average_confidence": avg,
        "valid_word_count": len(valid),
        "total_word_count": len(words),
        "high_confidence_count": high,
        "medium_confidence_count": med,
        "low_confidence_count": low,
        "low_confidence_ratio": round(low / len(valid), 4) if valid else 0.0,
        "high_threshold": high_threshold,
        "medium_threshold": medium_threshold,
        "note": "Engine confidence heuristic only; NOT measured transcription accuracy.",
    }


class NormalizedBox(BaseModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    width: float = Field(ge=0.0, le=1.0)
    height: float = Field(ge=0.0, le=1.0)


class PixelBox(BaseModel):
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(ge=0)
    height: int = Field(ge=0)


class OCRWordResult(BaseModel):
    word_identifier: str
    text: str
    confidence: float | None = None
    page_number: int = Field(ge=1)
    block_number: int = 0
    paragraph_number: int = 0
    line_number: int = 0
    normalized_bounding_box: NormalizedBox | None = None
    original_coordinate_reference: PixelBox | None = None
    coordinate_mappable: bool = True


class OCRPageOutput(BaseModel):
    page_number: int = Field(ge=1)
    original_width: int | None = None
    original_height: int | None = None
    processed_width: int | None = None
    processed_height: int | None = None
    raw_text: str = ""
    normalized_text: str = ""
    extraction_method: ExtractionMethod
    language_hints: list[str] = Field(default_factory=list)
    confidence_summary: dict[str, Any] = Field(default_factory=dict)
    word_count: int = 0
    words: list[OCRWordResult] = Field(default_factory=list)
    processing_duration_ms: float = 0.0
    transformation_metadata: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class OCRRunOutput(BaseModel):
    ocr_run_id: UUID
    investigation_case_id: UUID
    document_id: UUID
    document_version_id: UUID
    source_checksum: str
    engine_name: str
    engine_version: str | None = None
    is_mock: bool = False
    language_configuration: str
    preprocessing_profile: str
    processing_status: OCRRunStatus
    cache_hit: bool = False
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_ms: float | None = None
    page_count: int = 0
    raw_text: str = ""
    normalized_text: str = ""
    confidence_summary: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    error_message: str | None = None
    configuration_fingerprint: str


def _levenshtein(seq_a: list[str] | str, seq_b: list[str] | str) -> int:
    n, m = len(seq_a), len(seq_b)
    if n == 0:
        return m
    if m == 0:
        return n
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        curr = [i] + [0] * m
        a_item = seq_a[i - 1]
        for j in range(1, m + 1):
            cost = 0 if a_item == seq_b[j - 1] else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[m]


def compute_cer(reference: str, hypothesis: str) -> float | None:
    """Character Error Rate against verified reference text."""
    if not reference:
        return None
    return round(_levenshtein(reference, hypothesis) / len(reference), 4)


def compute_wer(reference: str, hypothesis: str) -> float | None:
    """Word Error Rate against verified reference text."""
    ref_words = reference.split()
    if not ref_words:
        return None
    hyp_words = hypothesis.split()
    return round(_levenshtein(ref_words, hyp_words) / len(ref_words), 4)


def evaluate_ocr_against_reference(reference: str, hypothesis: str) -> dict[str, Any]:
    """Reusable evaluation utility — use ONLY with human-verified ground truth."""
    norm_ref = normalize_ocr_text(reference)
    norm_hyp = normalize_ocr_text(hypothesis)
    return {
        "cer": compute_cer(reference, hypothesis),
        "wer": compute_wer(reference, hypothesis),
        "normalized_cer": compute_cer(norm_ref, norm_hyp),
        "normalized_wer": compute_wer(norm_ref, norm_hyp),
        "exact_match": reference == hypothesis,
        "normalized_match": norm_ref == norm_hyp,
    }

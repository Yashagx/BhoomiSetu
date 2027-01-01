"""Phase 6A.2 Single-Researcher Ground-Truth & Annotation Contracts.

Strictly isolated from production inference. Never fabricates human verification.
Single-researcher design: no mandatory dual-annotator or multi-user workflows.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel

ANNOTATION_SCHEMA_VERSION = "research_annotation_schema_v1.0.0"

AnnotationStatus = Literal[
    "NOT_STARTED",
    "DRAFT",
    "MACHINE_DRAFT",
    "HUMAN_REVIEWED_ASSISTED",
    "HUMAN_ANNOTATED_INDEPENDENT",
    "UNCERTAIN",
    "ILLEGIBLE",
    "NOT_PRESENT",
    "NOT_APPLICABLE",
    "EXCLUDED",
    "FINALIZED",
    "FROZEN",
]

AnnotationMode = Literal[
    "INDEPENDENT_MANUAL",
    "ASSISTED_DRAFT",
    "QUALITY_REVIEW",
    "FROZEN_READONLY",
]

ComparisonLabel = Literal[
    "UNANNOTATED",
    "OBSERVED_DIFFERENCE",
    "NO_DIFFERENCE",
    "EXPLAINED_DIFFERENCE",
    "POTENTIAL_INCONSISTENCY",
    "MISSING_SUPPORTING_RECORD",
    "NON_COMPARABLE",
    "INSUFFICIENT_EVIDENCE",
    "AMBIGUOUS",
]

_ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


class QualityIssue(BaseModel):
    severity: Literal["ERROR", "WARNING", "INFORMATIONAL"]
    code: str
    document_id: str
    field: str | None = None
    message: str


class IntraAnnotatorResult(BaseModel):
    status: Literal["NOT_AVAILABLE", "COMPUTED"] = "NOT_AVAILABLE"
    repeat_pairs: int = 0
    exact_agreement: float | None = None
    normalized_agreement: float | None = None
    note: str = "Optional intra-annotator consistency check; NOT inter-annotator agreement."


def validate_annotation_record(rec: dict[str, Any]) -> list[QualityIssue]:
    """Deterministic quality audit helping the single researcher spot potential mistakes."""
    issues: list[QualityIssue] = []
    did = str(rec.get("document_id") or "")
    status = str(rec.get("status") or "NOT_STARTED")

    if status in {"FINALIZED", "FROZEN"} and not rec.get("source_sha256"):
        issues.append(QualityIssue(severity="ERROR", code="MISSING_SOURCE_HASH", document_id=did, message="Missing source document SHA-256 hash."))

    cls = rec.get("classification_data") or {}
    if status in {"FINALIZED", "FROZEN"} and not cls.get("document_type"):
        issues.append(QualityIssue(severity="ERROR", code="MISSING_DOC_TYPE", document_id=did, field="document_type", message="Document classification type is required before finalization."))

    for m in rec.get("measurements_data") or []:
        if m.get("value") and not m.get("unit"):
            issues.append(QualityIssue(severity="WARNING", code="MISSING_UNIT", document_id=did, field="measurements", message=f"Measurement '{m.get('value')}' lacks an original unit."))

    for dt in rec.get("dates_data") or []:
        norm = str(dt.get("normalized_date") or "").strip()
        if norm:
            match = _ISO_DATE.fullmatch(norm)
            if not match:
                issues.append(QualityIssue(severity="ERROR", code="INVALID_DATE_FORMAT", document_id=did, field="dates", message=f"Normalized date '{norm}' is not ISO YYYY-MM-DD."))
            else:
                try:
                    date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
                except ValueError:
                    issues.append(QualityIssue(severity="ERROR", code="INVALID_CALENDAR_DATE", document_id=did, field="dates", message=f"Calendar date '{norm}' is invalid."))

    seen_fields: set[tuple[str, str]] = set()
    for f in rec.get("fields_data") or []:
        key = (str(f.get("field_name") or "").lower(), str(f.get("raw_value") or "").strip().lower())
        if key[0] and key[1]:
            if key in seen_fields:
                issues.append(QualityIssue(severity="WARNING", code="DUPLICATE_FIELD", document_id=did, field=key[0], message=f"Duplicate field annotation for {key[0]}='{f.get('raw_value')}'."))
            seen_fields.add(key)

    if status == "UNCERTAIN":
        issues.append(QualityIssue(severity="INFORMATIONAL", code="UNRESOLVED_UNCERTAINTY", document_id=did, message="Document remains marked UNCERTAIN."))

    return issues


def compute_intra_annotator_consistency(pairs: list[tuple[dict[str, Any], dict[str, Any]]]) -> IntraAnnotatorResult:
    """Compute optional single-researcher repeat consistency (never labeled inter-annotator)."""
    if not pairs:
        return IntraAnnotatorResult()
    exact_hits = 0
    norm_hits = 0
    for a, b in pairs:
        va = str(a.get("raw_value") or "").strip()
        vb = str(b.get("raw_value") or "").strip()
        if va == vb:
            exact_hits += 1
        if va.lower() == vb.lower():
            norm_hits += 1
    n = len(pairs)
    return IntraAnnotatorResult(
        status="COMPUTED",
        repeat_pairs=n,
        exact_agreement=round(exact_hits / n, 4),
        normalized_agreement=round(norm_hits / n, 4),
    )


def compute_release_checksum(snapshot: dict[str, Any]) -> str:
    raw = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

"""Phase 3C typed Pydantic contracts for Document Intelligence Agent and canonical land-record extraction.

Separates OCR confidence, extraction method, classification confidence, evidence match status,
normalization status, and human review status. Never combines them into one universal score.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

AGENT_VERSION_3C = "document_intelligence_agent_v1.0.0"
EXTRACTION_RULE_VERSION_3C = "state_multilingual_rules_v1.0.0"
INTELLIGENCE_SCHEMA_VERSION_3C = "canonical_land_record_v1.0.0"

DocumentCategory = Literal[
    "ownership_record",
    "mutation_record",
    "sale_deed",
    "survey_record",
    "dispute_record",
    "tax_assessment_record",
    "property_register_extract",
    "account_extract",
    "property_card",
    "pattadar_passbook",
    "pahani_record",
    "settlement_record",
    "certified_land_record",
    "tax_receipt",
    "encumbrance_certificate",
    "government_notice",
    "other",
    "unknown",
]

PartyRole = Literal[
    "landholder",
    "claimed_owner",
    "purchaser",
    "seller",
    "transferor",
    "transferee",
    "pattadar",
    "applicant",
    "taxpayer",
    "father",
    "mother",
    "spouse",
    "witness",
    "issuing_officer",
    "government_authority",
    "organization",
    "unknown",
]

FieldReviewStatus = Literal[
    "EXTRACTED",
    "EVIDENCE_SUPPORTED",
    "PARTIAL_EVIDENCE",
    "AMBIGUOUS",
    "MISSING",
    "UNSUPPORTED",
    "REQUIRES_REVIEW",
    "HUMAN_CONFIRMED",
    "HUMAN_CORRECTED",
    "REJECTED",
]

# Explicit standard metric conversion factors only — regional units NOT universally converted.
STANDARD_SQM_CONVERSIONS: dict[str, tuple[Decimal, str]] = {
    "sqm": (Decimal(1), "exact_metric_sq_m"),
    "sq.m": (Decimal(1), "exact_metric_sq_m"),
    "sq m": (Decimal(1), "exact_metric_sq_m"),
    "square meter": (Decimal(1), "exact_metric_sq_m"),
    "square meters": (Decimal(1), "exact_metric_sq_m"),
    "hectare": (Decimal(10000), "standard_si_hectare_to_sqm"),
    "hectares": (Decimal(10000), "standard_si_hectare_to_sqm"),
    "ha": (Decimal(10000), "standard_si_hectare_to_sqm"),
    "ha.": (Decimal(10000), "standard_si_hectare_to_sqm"),
    "हे": (Decimal(10000), "marathi_hectare_abbr_to_sqm"),
    "हे.": (Decimal(10000), "marathi_hectare_abbr_to_sqm"),
    "acre": (Decimal("4046.8564224"), "international_acre_to_sqm"),
    "acres": (Decimal("4046.8564224"), "international_acre_to_sqm"),
    "ac": (Decimal("4046.8564224"), "international_acre_to_sqm"),
    "ac.": (Decimal("4046.8564224"), "international_acre_to_sqm"),
    "are": (Decimal(100), "standard_si_are_to_sqm"),
    "ares": (Decimal(100), "standard_si_are_to_sqm"),
    "sqft": (Decimal("0.09290304"), "international_sqft_to_sqm"),
    "sq.ft": (Decimal("0.09290304"), "international_sqft_to_sqm"),
    "sq ft": (Decimal("0.09290304"), "international_sqft_to_sqm"),
    "square feet": (Decimal("0.09290304"), "international_sqft_to_sqm"),
    "cent": (Decimal("40.468564224"), "standard_cent_1_100_acre_to_sqm"),
    "cents": (Decimal("40.468564224"), "standard_cent_1_100_acre_to_sqm"),
    "decimal": (Decimal("40.468564224"), "standard_decimal_1_100_acre_to_sqm"),
    "decimals": (Decimal("40.468564224"), "standard_decimal_1_100_acre_to_sqm"),
}


def normalize_area_to_sqm(raw_area: str | None, raw_unit: str | None) -> dict[str, Any]:
    """Convert standard units to sq.m using Decimal. Leave regional units (bigha/katha/guntha) unconverted."""
    if not raw_area or not raw_unit:
        return {
            "raw_area": raw_area,
            "raw_unit": raw_unit,
            "normalized_area_sqm": None,
            "conversion_factor": None,
            "conversion_rule": None,
            "normalization_status": "MISSING_VALUE_OR_UNIT",
        }
    try:
        qty = Decimal(str(raw_area).strip().replace(",", ""))
    except (InvalidOperation, ValueError):
        return {
            "raw_area": raw_area,
            "raw_unit": raw_unit,
            "normalized_area_sqm": None,
            "conversion_factor": None,
            "conversion_rule": None,
            "normalization_status": "UNPARSEABLE_NUMERIC",
        }
    key = raw_unit.strip().lower()
    if key in STANDARD_SQM_CONVERSIONS:
        factor, rule = STANDARD_SQM_CONVERSIONS[key]
        sqm = (qty * factor).quantize(Decimal("0.01"))
        return {
            "raw_area": format(qty.normalize(), "f"),
            "raw_unit": raw_unit.strip(),
            "normalized_area_sqm": format(sqm, "f"),
            "conversion_factor": format(factor.normalize(), "f"),
            "conversion_rule": rule,
            "normalization_status": "NORMALIZED_STANDARD",
        }
    return {
        "raw_area": format(qty.normalize(), "f"),
        "raw_unit": raw_unit.strip(),
        "normalized_area_sqm": None,
        "conversion_factor": None,
        "conversion_rule": "regional_unit_no_universal_conversion",
        "normalization_status": "REGIONAL_UNIT_PRESERVED",
    }


# Research extraction expected-field profiles (NOT universal legal requirements)
EXPECTED_FIELD_PROFILES: dict[str, list[str]] = {
    "ownership_record": ["patta_number", "survey_number", "village", "land_extent", "party"],
    "mutation_record": ["document_number", "issue_date", "party", "survey_number", "land_extent"],
    "sale_deed": ["registration_number", "transaction_date", "party", "survey_number", "land_extent", "consideration_amount"],
    "survey_record": ["survey_number", "village", "land_extent"],
    "dispute_record": ["document_number", "issue_date", "party", "survey_number"],
    "tax_assessment_record": ["assessment_year", "tax_amount", "survey_number", "party"],
    "property_register_extract": ["survey_number", "village", "land_extent", "party"],
    "account_extract": ["account_number", "party", "land_extent"],
    "property_card": ["property_identifier", "survey_number", "land_extent"],
    "pattadar_passbook": ["patta_number", "account_number", "survey_number", "party", "mandal"],
    "pahani_record": ["survey_number", "village", "taluk", "land_extent", "party"],
    "settlement_record": ["khatian_number", "dag_number", "mouza", "land_extent"],
    "certified_land_record": ["document_number", "survey_number", "village", "land_extent"],
    "tax_receipt": ["receipt_number", "payment_date", "amount_paid", "revenue_period", "party"],
    "encumbrance_certificate": ["document_number", "issue_date", "survey_number"],
    "government_notice": ["document_number", "issue_date", "issuing_authority"],
    "other": ["survey_number", "village", "land_extent"],
    "unknown": ["survey_number", "village", "land_extent"],
}


class IntelligenceFieldRecord(BaseModel):
    field_id: str
    field_group: str = "parcel"
    field_name: str
    semantic_role: str | None = None
    raw_value: str | None = None
    normalized_value: str | None = None
    value_type: str = "string"
    extraction_method: str = "DETERMINISTIC"
    extraction_methods: list[str] = Field(default_factory=list)
    document_id: str | None = None
    document_version_id: str | None = None
    ocr_run_id: str | None = None
    page_number: int = 1
    source_word_ids: list[str] = Field(default_factory=list)
    supporting_text: str = ""
    bounding_regions: list[dict[str, Any]] = Field(default_factory=list)
    ocr_confidence: float | None = None
    evidence_match_status: str = "UNSUPPORTED"
    normalization_status: str = "RAW_ONLY"
    review_status: FieldReviewStatus = "EXTRACTED"
    uncertainty_reason: str | None = None
    candidate_spans: list[dict[str, Any]] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)


class DocumentClassification(BaseModel):
    predicted_category: DocumentCategory = "unknown"
    classification_method: str = "keyword_heuristic"
    classification_confidence: str = "LOW"  # Categorical — never arbitrary percentages
    alternatives: list[dict[str, Any]] = Field(default_factory=list)
    matched_signals: list[str] = Field(default_factory=list)
    ambiguous: bool = False
    user_declared_category: str | None = None
    human_confirmed_category: str | None = None


class CanonicalLandRecord(BaseModel):
    document_information: dict[str, Any] = Field(default_factory=dict)
    parties: list[dict[str, Any]] = Field(default_factory=list)
    land_parcels: list[dict[str, Any]] = Field(default_factory=list)
    location: dict[str, Any] = Field(default_factory=dict)
    measurements: list[dict[str, Any]] = Field(default_factory=list)
    transaction_information: dict[str, Any] = Field(default_factory=dict)
    revenue_information: dict[str, Any] = Field(default_factory=dict)
    review_information: dict[str, Any] = Field(default_factory=dict)


class DocumentIntelligenceInput(BaseModel):
    investigation_case_id: UUID | None = None
    document_id: str
    document_version_id: str | None = None
    ocr_run_id: str | None = None
    source_checksum: str = ""
    extraction_configuration: dict[str, Any] = Field(default_factory=dict)
    domain: str = "land_acquisition"
    optional_language_hints: list[str] = Field(default_factory=list)
    execution_mode: Literal["deterministic_only", "hybrid_local_llm"] = "hybrid_local_llm"
    user_declared_category: str | None = None
    hide_manifest_labels: bool = True


class DocumentIntelligenceResult(BaseModel):
    document_id: str
    document_version_id: str | None = None
    ocr_run_id: str | None = None
    agent_version: str = AGENT_VERSION_3C
    extraction_rule_version: str = EXTRACTION_RULE_VERSION_3C
    schema_version: str = INTELLIGENCE_SCHEMA_VERSION_3C
    execution_mode: str = "hybrid_local_llm"
    status: Literal["COMPLETED", "PARTIAL", "FAILED"] = "COMPLETED"
    classification: DocumentClassification
    canonical_record: CanonicalLandRecord
    fields: list[IntelligenceFieldRecord] = Field(default_factory=list)
    summary_text: str = ""
    summary_evidence_field_ids: list[str] = Field(default_factory=list)
    completeness: dict[str, Any] = Field(default_factory=dict)
    coverage: dict[str, Any] = Field(default_factory=dict)
    reconciliation: dict[str, Any] = Field(default_factory=dict)
    stage_timings_ms: dict[str, float] = Field(default_factory=dict)
    model_invocations: int = 0
    model_valid_json: bool | None = None
    fallback_used: bool = False
    warnings: list[str] = Field(default_factory=list)
    error_message: str | None = None
    created_at: datetime | None = None


def compute_intelligence_cache_key(
    *,
    source_checksum: str,
    document_version_id: str,
    ocr_run_id: str,
    ocr_correction_revision: str,
    agent_version: str,
    extraction_rule_version: str,
    language_configuration: str,
    model_version: str,
    prompt_version: str,
    schema_version: str,
    execution_mode: str,
) -> str:
    payload = {
        "source_checksum": source_checksum,
        "document_version_id": document_version_id,
        "ocr_run_id": ocr_run_id,
        "ocr_correction_revision": ocr_correction_revision,
        "agent_version": agent_version,
        "extraction_rule_version": extraction_rule_version,
        "language_configuration": language_configuration,
        "model_version": model_version,
        "prompt_version": prompt_version,
        "schema_version": schema_version,
        "execution_mode": execution_mode,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_evidence_linked_summary(
    classification: DocumentClassification,
    fields: list[IntelligenceFieldRecord],
    completeness: dict[str, Any],
) -> tuple[str, list[str]]:
    """Deterministic factual template populated ONLY from evidence-supported candidates."""
    supported = [f for f in fields if f.evidence_match_status in {"EXACT_MATCH", "NORMALIZED_MATCH"}]
    linked_ids: list[str] = []
    parts: list[str] = []

    cat_label = classification.predicted_category.replace("_", " ")
    parts.append(f"This document is classified as '{cat_label}' ({classification.classification_confidence} signal).")

    surveys = [f for f in supported if f.field_name == "survey_number" and f.raw_value]
    if surveys:
        linked_ids.append(surveys[0].field_id)
        parts.append(f"It references survey number {surveys[0].raw_value}.")

    extents = [f for f in supported if f.field_name == "land_extent" and f.raw_value]
    if extents:
        linked_ids.append(extents[0].field_id)
        parts.append(f"Reported land extent is {extents[0].raw_value}.")

    parties = [f for f in supported if f.field_group == "parties" and f.raw_value]
    if parties:
        linked_ids.extend(p.field_id for p in parties[:5])
        parts.append(f"{len(parties)} named party claim(s) were extracted.")

    ambig_n = completeness.get("ambiguous_count", 0)
    missing = completeness.get("missing_fields") or []
    if ambig_n:
        parts.append(f"{ambig_n} field(s) remain ambiguous and require human confirmation.")
    if missing:
        parts.append(f"Expected research fields not found: {', '.join(missing[:4])}.")
    parts.append("Evidence links establish OCR traceability only, not legal ownership or title validity.")
    return " ".join(parts), linked_ids


def sanitize_intelligence_export(payload: dict[str, Any]) -> dict[str, Any]:
    """Strip any accidental local paths, credentials, or internal configuration from JSON export."""
    blocked_keys = {"password", "secret", "token", "api_key", "aws_access_key_id", "aws_secret_access_key", "filesystem_path", "local_path", "ground_truth"}

    def _clean(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {k: _clean(v) for k, v in obj.items() if k.lower() not in blocked_keys}
        if isinstance(obj, list):
            return [_clean(i) for i in obj]
        if isinstance(obj, str) and (":\\" in obj or obj.startswith(("/etc/", "/var/"))):
            return "[REDACTED_LOCAL_PATH]"
        return obj

    return _clean(payload)

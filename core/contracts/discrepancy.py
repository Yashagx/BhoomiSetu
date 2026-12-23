"""Phase 4C typed Pydantic contracts for Cross-Document Reasoning Agent & Discrepancy Detection Engine.

Strictly decision support. Never declares legal ownership, fraud, criminal liability, or title validity.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

REASONING_AGENT_VERSION_4C = "cross_document_reasoning_agent_v1.0.0"
RULE_REGISTRY_VERSION_4C = "land_acquisition_rules_v1.0.0"

EligibilityStatus = Literal[
    "COMPARABLE",
    "CONDITIONALLY_COMPARABLE",
    "INSUFFICIENT_EVIDENCE",
    "DIFFERENT_ENTITY",
    "DIFFERENT_SEMANTIC_ROLE",
    "DIFFERENT_JURISDICTION",
    "NON_COMPARABLE",
    "REQUIRES_HUMAN_REVIEW",
]

FindingClassification = Literal[
    "VALUE_CONFLICT",
    "POTENTIAL_INCONSISTENCY",
    "MISSING_EVIDENCE",
    "REFERENCE_ANOMALY",
    "IDENTITY_UNCERTAINTY",
    "EXTRACTION_UNCERTAINTY",
    "TEMPORAL_REVIEW_REQUIRED",
]

FindingSeverity = Literal["HIGH", "MEDIUM", "LOW", "INFORMATIONAL"]

EvidenceStrength = Literal["STRONG", "MODERATE", "LIMITED", "INSUFFICIENT"]

FindingReviewStatus = Literal[
    "OPEN",
    "CONFIRMED_OBSERVATION",
    "DISMISSED",
    "FLAGGED_UNCERTAIN",
    "NEEDS_MORE_EVIDENCE",
    "EXTRACTION_ERROR",
    "STALE",
]


class DiscrepancyExplanation(BaseModel):
    what_observed: str
    records_disagree: str
    why_compared: str
    how_calculated: str
    supporting_evidence_summary: str
    alternative_explanations: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    recommended_next_check: str


class DiscrepancyFindingRecord(BaseModel):
    finding_id: str
    fingerprint: str
    case_id: str | None = None
    rule_id: str
    rule_version: str = RULE_REGISTRY_VERSION_4C
    category: str
    title: str
    description: str
    classification: FindingClassification
    severity: FindingSeverity
    evidence_strength: EvidenceStrength
    identity_certainty: str = "MODERATE"
    extraction_quality: str = "STANDARD"
    source_document_ids: list[str] = Field(default_factory=list)
    source_document_version_ids: list[str] = Field(default_factory=list)
    field_ids: list[str] = Field(default_factory=list)
    original_values: list[str] = Field(default_factory=list)
    normalized_values: list[str] = Field(default_factory=list)
    units: list[str | None] = Field(default_factory=list)
    source_page_numbers: list[int] = Field(default_factory=list)
    ocr_word_ids: list[str] = Field(default_factory=list)
    bounding_boxes: list[dict[str, Any]] = Field(default_factory=list)
    related_entity_ids: list[str] = Field(default_factory=list)
    related_relationship_ids: list[str] = Field(default_factory=list)
    comparison_calculation: dict[str, Any] = Field(default_factory=dict)
    eligibility_status: EligibilityStatus = "COMPARABLE"
    eligibility_reason: str = ""
    supporting_evidence: list[dict[str, Any]] = Field(default_factory=list)
    contrary_evidence: list[dict[str, Any]] = Field(default_factory=list)
    alternative_explanations: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    recommended_verification_action: str = ""
    explanation_structured: DiscrepancyExplanation | None = None
    review_status: FindingReviewStatus = "OPEN"


class ComparisonRecord(BaseModel):
    rule_id: str
    doc_a_id: str
    doc_b_id: str | None = None
    field_name: str
    eligibility_status: EligibilityStatus
    reason: str
    produced_finding: bool = False


class ReasoningRunInput(BaseModel):
    investigation_case_id: UUID | None = None
    selected_document_ids: list[str] = Field(default_factory=list)
    rounding_tolerance_pct: float = Field(default=1.0, ge=0.0, le=10.0)
    rounding_tolerance_sqm: float = Field(default=10.0, ge=0.0, le=500.0)
    execution_mode: Literal["deterministic_reasoning"] = "deterministic_reasoning"


class ReasoningRunResult(BaseModel):
    agent_version: str = REASONING_AGENT_VERSION_4C
    rule_registry_version: str = RULE_REGISTRY_VERSION_4C
    status: Literal["COMPLETED", "PARTIAL", "FAILED"] = "COMPLETED"
    findings: list[DiscrepancyFindingRecord] = Field(default_factory=list)
    comparisons: list[ComparisonRecord] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)
    duration_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)


def compute_finding_fingerprint(
    *,
    rule_id: str,
    document_ids: list[str],
    field_ids: list[str],
    normalized_values: list[str],
) -> str:
    """Order-independent stable fingerprint preventing duplicate findings from reversed pairs."""
    payload = {
        "rule_id": rule_id,
        "docs": sorted(str(d) for d in document_ids if d),
        "fields": sorted(str(f) for f in field_ids if f),
        "vals": sorted(str(v).strip().lower() for v in normalized_values if v),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def compute_reasoning_cache_key(
    *,
    case_id: str,
    document_version_ids: list[str],
    intelligence_run_ids: list[str],
    entity_run_id: str | None,
    field_review_revisions: list[str],
    rule_registry_version: str = RULE_REGISTRY_VERSION_4C,
    agent_version: str = REASONING_AGENT_VERSION_4C,
    rounding_tolerance_pct: float = 1.0,
) -> str:
    payload = {
        "case_id": case_id,
        "doc_versions": sorted(document_version_ids),
        "intel_runs": sorted(intelligence_run_ids),
        "entity_run_id": entity_run_id or "none",
        "field_revs": sorted(field_review_revisions),
        "rule_version": rule_registry_version,
        "agent_version": agent_version,
        "tol_pct": rounding_tolerance_pct,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

"""Phase 4D typed Pydantic contracts for Temporal Reasoning Agent, Timeline & As-of Date Intelligence.

Strictly decision support. Never invents dates, statutory mutation deadlines, or legal ownership states.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

TEMPORAL_AGENT_VERSION_4D = "temporal_reasoning_agent_v1.0.0"
TEMPORAL_RULE_VERSION_4D = "temporal_land_rules_v1.0.0"

DatePrecision = Literal[
    "EXACT_DAY",
    "MONTH",
    "YEAR",
    "DATE_RANGE",
    "FINANCIAL_YEAR",
    "AMBIGUOUS",
    "INVALID",
    "UNKNOWN",
]

DateSemanticRole = Literal[
    "document_issue_date",
    "execution_date",
    "registration_date",
    "transaction_date",
    "effective_date",
    "mutation_application_date",
    "mutation_order_date",
    "mutation_completion_date",
    "revenue_record_reference_date",
    "tax_payment_date",
    "assessment_period",
    "survey_date",
    "acquisition_notification_date",
    "award_date",
    "certification_date",
    "historical_reference_date",
    "unknown_date_role",
]

TemporalEventType = Literal[
    "LAND_TRANSACTION_RECORDED",
    "SALE_DEED_EXECUTED",
    "SALE_DEED_REGISTERED",
    "MUTATION_APPLICATION",
    "MUTATION_ORDER",
    "MUTATION_RECORDED",
    "REVENUE_RECORD_SNAPSHOT",
    "LANDHOLDER_CLAIM_RECORDED",
    "TAX_PAYMENT",
    "SURVEY_RECORDED",
    "PARCEL_SUBDIVISION_RECORDED",
    "GOVERNMENT_NOTICE",
    "ACQUISITION_NOTIFICATION",
    "COMPENSATION_REFERENCE",
    "DOCUMENT_ISSUED",
    "DOCUMENT_UPDATED",
    "OTHER",
    "UNKNOWN",
]

TemporalRelationType = Literal[
    "BEFORE",
    "AFTER",
    "SAME_DAY",
    "OVERLAPS",
    "DURING",
    "POSSIBLY_BEFORE",
    "POSSIBLY_AFTER",
    "ORDER_UNDETERMINED",
    "REFERENCES_EARLIER_EVENT",
    "DOCUMENTS_EVENT",
    "POSSIBLY_UPDATES",
    "SUPPORTS_EVENT",
]

ReconciliationState = Literal[
    "PERSISTS_AFTER_TEMPORAL_REVIEW",
    "EXPLAINED_BY_RECORDED_SEQUENCE",
    "POSSIBLY_EXPLAINED",
    "HISTORICAL_DIFFERENCE",
    "ADDITIONAL_EVIDENCE_REQUIRED",
    "TEMPORAL_UNCERTAINTY",
    "INSUFFICIENT_TEMPORAL_DATA",
    "NOT_TEMPORALLY_APPLICABLE",
]


class NormalizedDateResult(BaseModel):
    raw_value: str
    normalized_date: str | None = None
    earliest_date: str | None = None
    latest_date: str | None = None
    precision: DatePrecision = "UNKNOWN"
    alternatives: list[str] = Field(default_factory=list)
    uncertainty_reason: str | None = None


class TemporalEventRecord(BaseModel):
    event_id: str
    fingerprint: str
    case_id: str | None = None
    event_type: TemporalEventType = "UNKNOWN"
    title: str
    raw_date: str | None = None
    normalized_date: str | None = None
    earliest_date: str | None = None
    latest_date: str | None = None
    date_precision: DatePrecision = "UNKNOWN"
    date_semantic_role: DateSemanticRole = "unknown_date_role"
    source_document_id: str
    source_document_version_id: str | None = None
    source_intelligence_run_id: str | None = None
    source_field_ids: list[str] = Field(default_factory=list)
    source_page: int = 1
    ocr_word_ids: list[str] = Field(default_factory=list)
    evidence_text: str = ""
    related_person_names: list[str] = Field(default_factory=list)
    related_parcel_refs: list[str] = Field(default_factory=list)
    party_roles: list[str] = Field(default_factory=list)
    extraction_method: str = "DETERMINISTIC"
    evidence_strength: str = "MODERATE"
    review_status: str = "OPEN"
    inference_status: str = "RECORDED_CLAIM"
    uncertainty_reasons: list[str] = Field(default_factory=list)
    document_issue_date: str | None = None


class TemporalRelationshipRecord(BaseModel):
    relationship_id: str
    source_event_id: str
    target_event_id: str
    relationship_type: TemporalRelationType
    duration_days_min: int | None = None
    duration_days_max: int | None = None
    is_definite: bool = False
    explanation: str = ""


class TemporalReconciliationRecord(BaseModel):
    finding_id: str
    rule_id: str
    reconciliation_state: ReconciliationState
    explanation: str
    supporting_event_ids: list[str] = Field(default_factory=list)
    original_severity: str = "MEDIUM"
    recommended_priority: str = "NORMAL"


class TemporalRunInput(BaseModel):
    investigation_case_id: UUID | None = None
    execution_mode: Literal["deterministic_temporal"] = "deterministic_temporal"


class TemporalRunResult(BaseModel):
    agent_version: str = TEMPORAL_AGENT_VERSION_4D
    rule_version: str = TEMPORAL_RULE_VERSION_4D
    status: Literal["COMPLETED", "PARTIAL", "FAILED"] = "COMPLETED"
    events: list[TemporalEventRecord] = Field(default_factory=list)
    relationships: list[TemporalRelationshipRecord] = Field(default_factory=list)
    reconciliations: list[TemporalReconciliationRecord] = Field(default_factory=list)
    temporal_observations: list[dict[str, Any]] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)
    duration_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)


def compute_event_fingerprint(
    *,
    document_id: str,
    event_type: str,
    date_role: str,
    raw_date: str | None,
    parcel_refs: list[str],
) -> str:
    payload = {
        "doc": document_id,
        "type": event_type,
        "role": date_role,
        "raw": (raw_date or "").strip().lower(),
        "parcels": sorted(p.lower() for p in parcel_refs if p),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def compute_temporal_cache_key(
    *,
    case_id: str,
    document_version_ids: list[str],
    intelligence_run_ids: list[str],
    finding_revisions: list[str],
    agent_version: str = TEMPORAL_AGENT_VERSION_4D,
    rule_version: str = TEMPORAL_RULE_VERSION_4D,
) -> str:
    payload = {
        "case_id": case_id,
        "doc_vers": sorted(document_version_ids),
        "intel_runs": sorted(intelligence_run_ids),
        "finding_revs": sorted(finding_revisions),
        "agent_version": agent_version,
        "rule_version": rule_version,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()

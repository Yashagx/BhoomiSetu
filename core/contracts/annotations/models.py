"""Ground-truth annotation & discrepancy taxonomy schemas (isolated from inference)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from core.contracts.dataset.models import AnnotationLifecycle
from core.contracts.evidence.models import EvidenceReference, NormalizedBoundingBox

DISCREPANCY_TAXONOMY: dict[str, str] = {
    "D01": "Owner name mismatch",
    "D02": "Survey number mismatch",
    "D03": "Subdivision mismatch",
    "D04": "Land extent mismatch",
    "D05": "Document reference mismatch",
    "D06": "Date inconsistency",
    "D07": "Unexplained ownership transition",
    "D08": "Missing supporting document",
    "D09": "Duplicate document",
    "D10": "Jurisdiction mismatch",
    "D11": "Cross-state reference anomaly",
    "D12": "Mutation delay",
    "D13": "Transaction chronology anomaly",
    "D14": "Inconsistent land classification",
    "D15": "Other evidence-supported discrepancy",
}

DiscrepancyCategory = Literal[
    "D01", "D02", "D03", "D04", "D05", "D06", "D07", "D08",
    "D09", "D10", "D11", "D12", "D13", "D14", "D15",
]

DiscrepancyNature = Literal[
    "direct_contradiction",
    "potential_inconsistency",
    "missing_evidence",
    "ambiguous_interpretation",
    "expected_legitimate_difference",
]

EntityType = Literal[
    "person",
    "organization",
    "land_parcel",
    "government_authority",
    "document",
    "transaction",
    "event",
]


class FieldAnnotation(BaseModel):
    field_id: str
    document_id: str
    field_name: str
    raw_value: str | None = None
    normalized_value: str | None = None
    data_type: Literal["string", "number", "date", "area", "identifier", "list", "unknown"] = "string"
    original_language: str | None = None
    page_number: int = Field(default=1, ge=1)
    bounding_box: NormalizedBoundingBox | None = None
    evidence_text: str | None = None
    annotation_source: Literal["manifest_note", "human_transcription", "machine_proposed", "unknown"] = (
        "manifest_note"
    )
    annotation_method: str = "manual_seed_from_manifest_unverified"
    annotation_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    verification_status: AnnotationLifecycle = "REQUIRES_REVIEW"
    reviewer: str | None = None
    reviewed_at: datetime | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def prevent_machine_human_verified(self) -> FieldAnnotation:
        if self.verification_status == "HUMAN_VERIFIED":
            if self.annotation_source == "machine_proposed" and not self.reviewer:
                raise ValueError("Machine-proposed fields cannot be HUMAN_VERIFIED without a human reviewer.")
            if not self.reviewer or not self.reviewed_at:
                raise ValueError("HUMAN_VERIFIED status requires explicit reviewer and reviewed_at.")
        return self


class EntityAnnotation(BaseModel):
    entity_id: str
    case_id: str
    entity_type: EntityType
    canonical_label: str | None = None
    raw_mentions: list[str] = Field(default_factory=list)
    document_ids: list[str] = Field(default_factory=list)
    verification_status: AnnotationLifecycle = "REQUIRES_REVIEW"
    notes: str | None = None


class DocumentAnnotation(BaseModel):
    annotation_version: str = "1.0.0"
    dataset_version: str = "1.0.0"
    document_id: str
    case_id: str
    document_classification: str
    document_language: list[str]
    issuing_authority: str | None = None
    document_date: str | None = None
    document_identifiers: list[str] = Field(default_factory=list)
    parties_mentioned: list[str] = Field(default_factory=list)
    property_summary: str | None = None
    referenced_documents: list[str] = Field(default_factory=list)
    overall_status: AnnotationLifecycle = "REQUIRES_REVIEW"
    missing_fields: list[str] = Field(default_factory=list)
    uncertain_fields: list[str] = Field(default_factory=list)
    fields: list[FieldAnnotation] = Field(default_factory=list)
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    updated_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    notes: str | None = None


class DiscrepancyAnnotation(BaseModel):
    discrepancy_id: str
    case_id: str
    discrepancy_type: DiscrepancyCategory
    taxonomy_label: str
    nature: DiscrepancyNature
    involved_document_ids: list[str]
    involved_field_ids: list[str] = Field(default_factory=list)
    observed_values: dict[str, Any] = Field(default_factory=dict)
    expected_relationship: str
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    explanation: str
    severity_annotation: Literal["low", "medium", "high", "informational"] = "medium"
    verification_status: AnnotationLifecycle = "REQUIRES_REVIEW"
    ambiguity_notes: str | None = None
    recommended_review_action: str


class CaseGroundTruth(BaseModel):
    annotation_version: str = "1.0.0"
    dataset_version: str = "1.0.0"
    case_id: str
    state: str
    document_ids: list[str]
    expected_entities: list[EntityAnnotation] = Field(default_factory=list)
    expected_document_links: list[dict[str, str]] = Field(default_factory=list)
    candidate_discrepancy_ids: list[str] = Field(default_factory=list)
    confirmed_discrepancy_ids: list[str] = Field(default_factory=list)
    expected_review_actions: list[str] = Field(default_factory=list)
    verification_status: AnnotationLifecycle = "REQUIRES_REVIEW"
    updated_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    notes: str | None = None

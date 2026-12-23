"""Pydantic request and response schemas for Phase 2A Case & Document Management."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("*")
    @classmethod
    def no_nul(cls, value):
        if isinstance(value, str) and "\x00" in value:
            raise ValueError("NUL is not valid text")
        return value


class ParcelReferenceIn(Input):
    country: str = Field(default="India", max_length=64)
    state: str | None = Field(default=None, max_length=64)
    district: str | None = Field(default=None, max_length=128)
    taluk_or_tehsil: str | None = Field(default=None, max_length=128)
    village: str | None = Field(default=None, max_length=128)
    survey_number: str | None = Field(default=None, max_length=64)
    subdivision_number: str | None = Field(default=None, max_length=64)
    parcel_reference: str | None = Field(default=None, max_length=128)
    patta_khatian_reference: str | None = Field(default=None, max_length=128)
    original_area: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=6)
    original_unit: str | None = Field(default=None, max_length=32)
    reference_notes: str | None = None

    @model_validator(mode="after")
    def validate_reference(self):
        if not (self.survey_number or self.parcel_reference or self.patta_khatian_reference):
            raise ValueError("Provide a parcel identifier")
        return self


class ParcelReferenceOut(BaseModel):
    id: uuid.UUID
    investigation_case_id: uuid.UUID
    country: str
    state: str | None
    district: str | None
    taluk_or_tehsil: str | None
    village: str | None
    survey_number: str | None
    subdivision_number: str | None
    parcel_reference: str | None
    patta_khatian_reference: str | None
    original_area: float | None
    original_unit: str | None
    reference_notes: str | None
    is_user_entered: bool
    created_at: datetime


class CaseCreateIn(Input):
    title: str = Field(min_length=3, max_length=256)
    description: str | None = None
    investigation_type: str = Field(default="land_acquisition", max_length=64)
    domain: str = Field(default="land_acquisition", max_length=64)
    priority: str = Field(default="MEDIUM", max_length=16)
    country: str = Field(default="India", max_length=64)
    state: str | None = Field(default=None, max_length=64)
    district: str | None = Field(default=None, max_length=128)
    taluk_or_tehsil: str | None = Field(default=None, max_length=128)
    village: str | None = Field(default=None, max_length=128)
    administrative_code: str | None = Field(default=None, max_length=64)
    pin_code: str | None = Field(default=None, max_length=16)
    jurisdiction: str | None = Field(default=None, max_length=256)
    parcels: list[ParcelReferenceIn] = Field(default_factory=list)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)


class CaseUpdateIn(Input):
    expected_version: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=3, max_length=256)
    description: str | None = None
    investigation_type: str | None = Field(default=None, max_length=64)
    priority: str | None = Field(default=None, max_length=16)
    country: str | None = Field(default=None, max_length=64)
    state: str | None = Field(default=None, max_length=64)
    district: str | None = Field(default=None, max_length=128)
    taluk_or_tehsil: str | None = Field(default=None, max_length=128)
    village: str | None = Field(default=None, max_length=128)
    administrative_code: str | None = Field(default=None, max_length=64)
    pin_code: str | None = Field(default=None, max_length=16)
    jurisdiction: str | None = Field(default=None, max_length=256)


class CaseTransitionIn(Input):
    target_status: str = Field(max_length=32)
    expected_version: int = Field(ge=1)
    reason: str | None = Field(default=None, max_length=500)


class CaseArchiveIn(Input):
    expected_version: int = Field(ge=1)
    reason: str = Field(min_length=3, max_length=500)


class CaseRestoreIn(Input):
    expected_version: int = Field(ge=1)
    reason: str | None = Field(default=None, max_length=500)


class CaseOut(BaseModel):
    id: uuid.UUID
    case_number: str
    title: str
    description: str | None
    investigation_type: str
    domain: str
    country: str
    state: str | None
    district: str | None
    taluk_or_tehsil: str | None
    village: str | None
    administrative_code: str | None
    pin_code: str | None
    jurisdiction: str | None
    status: str
    previous_status: str | None
    archive_reason: str | None
    priority: str
    is_synthetic_sandbox: bool
    source_dataset_case_id: str | None
    source_dataset_version: str | None
    version: int
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None
    document_count: int = 0
    parcel_count: int = 0


class CaseListOut(BaseModel):
    items: list[CaseOut]
    total: int
    page: int
    page_size: int


class CaseNoteIn(Input):
    category: str = Field(default="general", max_length=32)
    content: str = Field(min_length=1, max_length=4000)


class CaseNoteOut(BaseModel):
    id: uuid.UUID
    investigation_case_id: uuid.UUID
    category: str
    content: str
    author_actor: str
    is_edited: bool
    created_at: datetime
    updated_at: datetime


class ActivityEventOut(BaseModel):
    id: uuid.UUID
    event_type: str
    actor_type: str
    actor_reference: str | None
    resource_type: str
    resource_id: str | None
    action: str
    request_id: str | None
    sanitized_metadata: dict[str, Any]
    timestamp: datetime


class ReadinessItemOut(BaseModel):
    key: str
    label: str
    completed: bool


class CaseReadinessOut(BaseModel):
    indicator_label: str
    disclaimer: str
    readiness_percent: int
    completed_count: int
    total_count: int
    doc_count: int
    parcel_count: int
    validation_failures: int
    document_request_notes: int
    open_request_ids: list[str]
    expected_categories: list[str]
    missing_categories: list[str]
    items: list[ReadinessItemOut]
    recommended_next_action: str


class CaseSummaryOut(BaseModel):
    case: CaseOut
    parcels: list[ParcelReferenceOut]
    readiness: CaseReadinessOut
    notes_count: int
    documents_count: int


class CaseStatisticsOut(BaseModel):
    total_investigations: int
    active_investigations: int
    draft_investigations: int
    collecting_documents_investigations: int
    ready_for_analysis_investigations: int
    archived_investigations: int
    uploaded_operational_documents: int
    synthetic_sandbox_investigations: int
    recent_investigations: list[CaseOut]


class DocumentVersionOut(BaseModel):
    integrity_status:str
    verified_at:datetime|None
    replacement_reason:str|None
    id: uuid.UUID
    document_id: uuid.UUID
    version_number: int
    storage_provider: str
    checksum_sha256: str
    mime_type: str
    file_size_bytes: int
    page_count: int
    preprocessing_metadata: dict[str, Any]
    created_at: datetime


class DocumentOut(BaseModel):
    revision:int
    group_name:str|None
    review_status:str
    archived_at:datetime|None
    archive_reason:str|None
    id: uuid.UUID
    investigation_case_id: uuid.UUID
    document_type: str
    classification_status: str
    original_filename: str
    source_category: str
    issuing_authority: str | None
    issue_date: date | None
    primary_language: str | None
    jurisdiction: str | None
    processing_status: str
    current_version_number: int
    notes: str | None
    created_at: datetime
    updated_at: datetime
    latest_version: DocumentVersionOut | None = None


class SandboxReplayIn(Input):
    dataset_case_id: str = Field(min_length=3, max_length=64)


class SandboxReplayOut(BaseModel):
    case: CaseOut
    imported_documents: int
    ground_truth_excluded: bool = True
    message: str

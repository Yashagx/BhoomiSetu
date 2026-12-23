"""Canonical dataset, case registry, split, and integrity Pydantic models."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

AnnotationLifecycle = Literal[
    "UNANNOTATED",
    "MACHINE_PROPOSED",
    "REQUIRES_REVIEW",
    "HUMAN_VERIFIED",
    "REJECTED",
    "AMBIGUOUS",
]


class CanonicalDocumentRecord(BaseModel):
    document_id: str = Field(min_length=3, max_length=64)
    dataset_version: str = "1.0.0"
    case_id: str = Field(min_length=3, max_length=64)
    original_filename: str
    relative_path: str
    state: str
    district: str | None = None
    taluk_or_tehsil: str | None = None
    village: str | None = None
    jurisdiction: str | None = None
    document_type: str
    document_subtype: str | None = None
    document_title: str | None = None
    issuing_authority: str | None = None
    issue_date: str | None = None
    primary_language: str
    secondary_languages: list[str] = Field(default_factory=list)
    script: list[str] = Field(default_factory=list)
    file_format: str
    mime_type: str
    file_size_bytes: int = Field(ge=0)
    image_width: int | None = Field(default=None, ge=1)
    image_height: int | None = Field(default=None, ge=1)
    page_count: int = Field(default=1, ge=1)
    checksum_sha256: str = Field(min_length=64, max_length=64)
    source_category: Literal["synthetic_approved_specimen", "fixture", "other"] = (
        "synthetic_approved_specimen"
    )
    synthetic_status: bool = True
    approval_status: str = "guide_approved_synthetic"
    annotation_status: AnnotationLifecycle = "UNANNOTATED"
    ground_truth_status: AnnotationLifecycle = "UNANNOTATED"
    processing_status: str = "unprocessed_original"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    notes: str | None = None

    @field_validator("relative_path")
    @classmethod
    def must_be_portable_relative(cls, value: str) -> str:
        if "\\" in value or value.startswith("/") or ":" in value or ".." in value.split("/"):
            raise ValueError("relative_path must be a portable forward-slash relative path.")
        return value

    @field_validator("checksum_sha256")
    @classmethod
    def valid_hex_sha256(cls, value: str) -> str:
        v = value.lower()
        if len(v) != 64 or any(c not in "0123456789abcdef" for c in v):
            raise ValueError("checksum_sha256 must be a 64-char lowercase hex string.")
        return v


class CanonicalDatasetManifest(BaseModel):
    manifest_version: str = "1.0.0"
    dataset_version: str = "1.0.0"
    previous_manifest_version: str | None = "0.1.0"
    previous_manifest_path: str | None = "datasets/manifests/dataset_manifest.json"
    generated_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    dataset_name: str
    originals_preserved_in_place: bool = True
    total_documents: int = Field(ge=0)
    total_cases: int = Field(ge=0)
    states: list[str]
    change_summary: str
    documents: list[CanonicalDocumentRecord]


class CaseRecord(BaseModel):
    case_id: str
    legacy_case_id: str | None = None
    case_title: str
    state: str
    district: str | None = None
    locality: str | None = None
    domain: str = "land_acquisition"
    synthetic_status: bool = True
    document_ids: list[str]
    document_count: int = Field(ge=0)
    dataset_version: str = "1.0.0"
    annotation_status: AnnotationLifecycle = "UNANNOTATED"
    validation_status: Literal["valid", "warnings", "errors", "pending"] = "pending"
    review_status: Literal["pending_human_review", "in_review", "reviewed"] = "pending_human_review"


class CaseRegistry(BaseModel):
    registry_version: str = "1.0.0"
    dataset_version: str = "1.0.0"
    generated_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    total_cases: int = Field(ge=0)
    states_represented: list[str]
    cases: list[CaseRecord]


class ValidationFinding(BaseModel):
    severity: Literal["error", "warning", "info"]
    code: str
    message: str
    document_id: str | None = None
    case_id: str | None = None


class IntegrityReport(BaseModel):
    dataset_version: str
    manifest_version: str
    validated_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    status: Literal["valid", "warnings", "failed"]
    total_documents: int
    verified_files: int
    missing_files: int
    hash_mismatches: int
    duplicate_document_ids: int
    duplicate_file_hashes: int
    corrupted_images: int
    invalid_references: int
    cross_split_duplicates: int
    error_count: int
    warning_count: int
    info_count: int
    findings: list[ValidationFinding] = Field(default_factory=list)
    note: str = (
        "Intentional document discrepancies (e.g., area/owner mismatches) are research evaluation "
        "cases and are never treated as technical file corruption."
    )

"""Reusable evidence provenance contracts (bounding box null-safe)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from core.contracts.dataset.models import AnnotationLifecycle


class NormalizedBoundingBox(BaseModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    width: float = Field(gt=0.0, le=1.0)
    height: float = Field(gt=0.0, le=1.0)

    @model_validator(mode="after")
    def within_unit_bounds(self) -> NormalizedBoundingBox:
        if self.x + self.width > 1.0001 or self.y + self.height > 1.0001:
            raise ValueError("Normalized bounding box extends past image boundary (1.0).")
        return self


class EvidenceReference(BaseModel):
    evidence_id: str = Field(min_length=3, max_length=128)
    dataset_version: str = "1.0.0"
    case_id: str
    document_id: str
    page_number: int = Field(default=1, ge=1)
    field_id: str | None = None
    raw_text: str | None = None
    source_image_checksum: str = Field(min_length=64, max_length=64)
    bounding_box: NormalizedBoundingBox | None = None
    coordinate_system: Literal["normalized_top_left_0_1", "unavailable"] = "unavailable"
    extraction_method: str = "manual_or_manifest_metadata"
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    verification_status: AnnotationLifecycle = "REQUIRES_REVIEW"

    @field_validator("source_image_checksum")
    @classmethod
    def valid_sha(cls, value: str) -> str:
        v = value.lower()
        if len(v) != 64 or any(c not in "0123456789abcdef" for c in v):
            raise ValueError("source_image_checksum must be a valid 64-char SHA-256 hex digest.")
        return v

    @model_validator(mode="after")
    def sync_coord_system(self) -> EvidenceReference:
        if self.bounding_box is None and self.coordinate_system != "unavailable":
            raise ValueError("coordinate_system must be 'unavailable' when bounding_box is null.")
        if self.bounding_box is not None and self.coordinate_system == "unavailable":
            raise ValueError("Specify coordinate_system when bounding_box is provided.")
        return self

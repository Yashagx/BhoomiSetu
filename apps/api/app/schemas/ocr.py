"""Pydantic API schemas for Phase 3A OCR endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class OCRStartIn(BaseModel):
    version_id: uuid.UUID | None = None
    languages: str | None = Field(default=None, max_length=64)
    preprocessing_profile: str = Field(default="standard", max_length=32)
    force_reprocess: bool = False
    run_sync: bool = False


class OCRCaseBatchIn(BaseModel):
    languages: str | None = Field(default=None, max_length=64)
    preprocessing_profile: str = Field(default="standard", max_length=32)
    force_reprocess: bool = False


class OCRCorrectionIn(BaseModel):
    page_number: int = Field(ge=1)
    word_identifier: str | None = Field(default=None, max_length=64)
    corrected_value: str = Field(min_length=1, max_length=2000)
    reason: str | None = Field(default=None, max_length=500)


class OCRCorrectionOut(BaseModel):
    id: uuid.UUID
    ocr_run_id: uuid.UUID
    page_number: int
    word_identifier: str | None
    original_value: str | None
    corrected_value: str
    region_reference: dict[str, Any] | None
    reason: str | None
    actor_type: str
    actor_reference: str
    created_at: datetime


class OCRRunSummaryOut(BaseModel):
    id: uuid.UUID
    investigation_case_id: uuid.UUID
    document_id: uuid.UUID
    document_version_id: uuid.UUID
    source_checksum: str
    engine_name: str
    engine_version: str | None
    is_mock: bool
    language_configuration: str
    preprocessing_profile: str
    status: str
    cache_hit: bool
    page_count: int
    confidence_summary: dict[str, Any]
    warnings: list[str]
    error_message: str | None
    duration_ms: float | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class OCRRunDetailOut(OCRRunSummaryOut):
    raw_text: str | None
    normalized_text: str | None
    configuration_fingerprint: str
    corrections: list[OCRCorrectionOut] = Field(default_factory=list)


class OCRPageSummaryOut(BaseModel):
    id: uuid.UUID
    ocr_run_id: uuid.UUID
    page_number: int
    original_width: int | None
    original_height: int | None
    processed_width: int | None
    processed_height: int | None
    extraction_method: str
    language_hints: list[str]
    raw_text: str | None
    normalized_text: str | None
    confidence_summary: dict[str, Any]
    word_count: int
    transformation_metadata: dict[str, Any]
    warnings: list[str]
    processing_duration_ms: float | None


class OCRPageDetailOut(OCRPageSummaryOut):
    words: list[dict[str, Any]]
    corrections: list[OCRCorrectionOut] = Field(default_factory=list)

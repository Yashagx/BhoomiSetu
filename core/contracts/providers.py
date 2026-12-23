"""Shared Pydantic contracts for providers and system metadata."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class LLMRequest(BaseModel):
    task_type: str = Field(min_length=1, max_length=64)
    prompt: str = Field(min_length=1, max_length=50000)
    system_instruction: str | None = None
    max_output_tokens: int = Field(default=512, ge=1, le=8192)
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    json_schema: dict[str, Any] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    provider_id: str
    model_id: str
    is_mock: bool = True
    structured_result: dict[str, Any] = Field(default_factory=dict)
    raw_text: str = ""
    token_usage: TokenUsage | None = None
    estimated_cost_usd: float | None = None
    duration_ms: float = 0.0
    finish_reason: str | None = None
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class BoundingRegion(BaseModel):
    x: float
    y: float
    width: float
    height: float
    unit: Literal["pixel", "normalized"] = "normalized"


class OCRPageResult(BaseModel):
    page_number: int = Field(ge=1)
    text: str = ""
    language: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    bounding_regions: list[BoundingRegion] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class OCRRequest(BaseModel):
    document_id: str = Field(min_length=1, max_length=128)
    source_reference: str = Field(min_length=1, max_length=512)
    language_hints: list[str] = Field(default_factory=list)
    max_pages: int = Field(default=10, ge=1, le=100)


class OCRResponse(BaseModel):
    provider_id: str
    is_mock: bool = True
    document_id: str
    pages: list[OCRPageResult] = Field(default_factory=list)
    detected_languages: list[str] = Field(default_factory=list)
    overall_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    duration_ms: float = 0.0
    finish_reason: str | None = None
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None


class StoredObjectMetadata(BaseModel):
    provider_id: str
    object_key: str
    size_bytes: int = Field(ge=0)
    sha256: str
    content_type: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

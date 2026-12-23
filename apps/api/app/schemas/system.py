"""API schemas for health, readiness, status, capabilities, and errors."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    request_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    application: str
    version: str
    environment: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ComponentReadiness(BaseModel):
    name: str
    status: Literal["ready", "not_configured", "disabled", "unavailable", "mock"]
    detail: str


class ReadinessResponse(BaseModel):
    ready: bool
    environment: str
    components: list[ComponentReadiness]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SystemStatusResponse(BaseModel):
    application: str
    version: str
    environment: str
    backend: Literal["online"] = "online"
    aws_execution: bool
    aws_region: str
    aws_project_budget_usd: float
    aws_protected_reserve_usd: float
    aws_out_of_pocket_allowed: bool
    llm_provider: str
    ocr_provider: str
    storage_provider: str
    storage_available: bool
    database_status: Literal["not_configured", "unavailable", "connected"]
    request_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CapabilityItem(BaseModel):
    id: str
    label: str
    status: Literal["implemented", "mock", "planned", "deferred"]
    phase: str
    description: str


class CapabilitiesResponse(BaseModel):
    application: str
    version: str
    phase: str = "1A"
    capabilities: list[CapabilityItem]
    notes: list[str]

"""Versioned /api/v1 system and health endpoints."""

from __future__ import annotations

from typing import Annotated

from app.configuration.dependencies import get_settings
from app.schemas.system import (
    CapabilitiesResponse,
    HealthResponse,
    ReadinessResponse,
    SystemStatusResponse,
)
from app.services.system_status import (
    build_capabilities,
    build_readiness,
    build_system_status,
)
from fastapi import APIRouter, Depends, Request

from core.configuration.settings import Settings

router = APIRouter(prefix="/api/v1", tags=["system"])


SettingsDep = Annotated[Settings, Depends(get_settings)]


@router.get("/health", response_model=HealthResponse, summary="Versioned liveness probe")
def v1_health(settings: SettingsDep) -> HealthResponse:
    return HealthResponse(
        application=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
    )


@router.get("/ready", response_model=ReadinessResponse, summary="Component readiness check")
def v1_ready(settings: SettingsDep) -> ReadinessResponse:
    return build_readiness(settings)


@router.get("/system/status", response_model=SystemStatusResponse, summary="Live system status")
def v1_system_status(request: Request, settings: SettingsDep) -> SystemStatusResponse:
    req_id = getattr(request.state, "request_id", "-")
    return build_system_status(settings, req_id)


@router.get(
    "/system/capabilities",
    response_model=CapabilitiesResponse,
    summary="Implemented vs planned capabilities",
)
def v1_system_capabilities(settings: SettingsDep) -> CapabilitiesResponse:
    return build_capabilities(settings)

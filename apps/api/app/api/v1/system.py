"""Versioned /api/v1 system, health, cloud readiness, and transfer-preview endpoints."""

from __future__ import annotations

from typing import Annotated, Any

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
from pydantic import BaseModel

from core.auth import preview_data_transfer
from core.cloud import CloudExecutionPolicy, CloudReadinessService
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


@router.get(
    "/system/cloud-readiness",
    summary="Local fail-closed cloud readiness, service matrix, and cost estimates (zero AWS calls)",
)
def v1_system_cloud_readiness(settings: SettingsDep) -> dict[str, Any]:
    policy = CloudExecutionPolicy(aws_execution_enabled=settings.AWS_EXECUTION_ENABLED)
    summary = CloudReadinessService(policy).build_status_summary(region=settings.AWS_REGION)
    summary["deployment_environment"] = settings.DEPLOYMENT_ENVIRONMENT
    summary["intelligence_mode"] = settings.INTELLIGENCE_MODE
    summary["cloud_model_execution"] = settings.CLOUD_MODEL_EXECUTION
    return summary


class TransferPreviewIn(BaseModel):
    text: str
    model_id: str = "amazon.nova-micro-v1:0"
    mask_pii: bool = True
    max_output_tokens: int = 360


@router.post(
    "/system/transfer-preview",
    summary="Local privacy & cost preview for future optional managed AI requests (zero external transmission)",
)
def v1_system_transfer_preview(payload: TransferPreviewIn, settings: SettingsDep) -> dict[str, Any]:
    return preview_data_transfer(
        text=payload.text,
        model_id=payload.model_id,
        region=settings.AWS_REGION,
        mask_pii=payload.mask_pii,
        max_output_tokens=payload.max_output_tokens,
    )

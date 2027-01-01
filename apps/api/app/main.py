"""FastAPI application factory for BhoomiSetu AI (Phase 1A Foundation)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.annotations import annotations_router
from app.api.v1.auth import auth_router
from app.api.v1.cases import cases_router, sandbox_router
from app.api.v1.database import db_router
from app.api.v1.datasets import dataset_router, research_router
from app.api.v1.discrepancies import discrepancies_router
from app.api.v1.entities import entities_router
from app.api.v1.evaluation import evaluation_router
from app.api.v1.experiments import experiments_router
from app.api.v1.evidence import router as evidence_router
from app.api.v1.graph import graph_router
from app.api.v1.intelligence import intelligence_router
from app.api.v1.models import models_router
from app.api.v1.ocr import ocr_router
from app.api.v1.orchestration import orchestration_router
from app.api.v1.reports import reports_router
from app.api.v1.system import router as system_router
from app.api.v1.timeline import timeline_router
from app.api.v1.verification import verification_router
from app.configuration.dependencies import get_settings
from app.middleware.request_context import RequestContextMiddleware
from app.schemas.system import ErrorResponse, HealthResponse
from core.configuration.settings import Settings
from core.db.session import dispose_all_engines
from core.observability.logging import configure_logging

logger = logging.getLogger("bhoomisetu.api")


def create_app(settings_override: Settings | None = None) -> FastAPI:
    cfg = settings_override or get_settings()
    configure_logging(cfg.APP_LOG_LEVEL)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        logger.info(
            f"Starting {cfg.APP_NAME} v{cfg.APP_VERSION} env={cfg.APP_ENV} "
            f"aws_execution={cfg.AWS_EXECUTION_ENABLED} llm={cfg.LLM_PROVIDER} "
            f"ocr={cfg.OCR_PROVIDER} storage={cfg.STORAGE_PROVIDER}"
        )
        if cfg.DATABASE_URL:
            try:
                from core.db.ocr_service import recover_stale_ocr_jobs
                from core.db.session import session_scope

                with session_scope(cfg.DATABASE_URL) as s:
                    recovered = recover_stale_ocr_jobs(s)
                    if recovered:
                        logger.info(f"Recovered {recovered} stale interrupted OCR job(s) -> FAILED.")
            except (OSError, RuntimeError) as exc:
                logger.warning(f"Stale OCR recovery skipped at startup: {exc.__class__.__name__}")
        yield
        dispose_all_engines()
        logger.info(f"Shutting down {cfg.APP_NAME}")

    app = FastAPI(
        title=cfg.APP_NAME,
        version=cfg.APP_VERSION,
        description=(
            "BhoomiSetu AI — LLM-powered, multi-agent, domain-specialized legal and "
            "public-record intelligence framework (local institutional platform)."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    if settings_override is not None:
        app.dependency_overrides[get_settings] = lambda: settings_override

    app.add_middleware(RequestContextMiddleware)

    _PUBLIC_API_PATHS = {
        "/api/v1/health",
        "/api/v1/ready",
        "/api/v1/system/status",
        "/api/v1/system/capabilities",
        "/api/v1/system/cloud-readiness",
        "/api/v1/system/transfer-preview",
        "/api/v1/auth/status",
        "/api/v1/auth/login",
        "/api/v1/auth/logout",
    }

    @app.middleware("http")
    async def enforce_hosted_auth(request: Request, call_next):
        path = request.url.path
        if (
            cfg.AUTH_ENABLED
            and request.method != "OPTIONS"
            and path.startswith("/api/v1/")
            and path not in _PUBLIC_API_PATHS
        ):
            from app.api.v1.auth import _SESSION_COOKIE, get_auth_service

            svc = get_auth_service(cfg)
            user = svc.verify_session_token(request.cookies.get(_SESSION_COOKIE))
            if user is None:
                req_id = getattr(request.state, "request_id", "-")
                return JSONResponse(
                    status_code=401,
                    content=ErrorResponse(
                        error_code="AUTH_REQUIRED",
                        message="Authentication required.",
                        request_id=req_id,
                    ).model_dump(mode="json"),
                )
            request.state.auth_user = user
        return await call_next(request)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.allowed_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        req_id = getattr(request.state, "request_id", "-")
        body = ErrorResponse(
            error_code=f"HTTP_{exc.status_code}",
            message=str(exc.detail),
            request_id=req_id,
        )
        return JSONResponse(status_code=exc.status_code, content=body.model_dump(mode="json"))

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        req_id = getattr(request.state, "request_id", "-")
        body = ErrorResponse(
            error_code="VALIDATION_ERROR",
            message=f"Invalid request ({len(exc.errors())} issue(s)).",
            request_id=req_id,
        )
        return JSONResponse(status_code=422, content=body.model_dump(mode="json"))

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        req_id = getattr(request.state, "request_id", "-")
        logger.exception(f"Unhandled error: {exc.__class__.__name__}")
        body = ErrorResponse(
            error_code="INTERNAL_ERROR",
            message="An unexpected server error occurred.",
            request_id=req_id,
        )
        return JSONResponse(status_code=500, content=body.model_dump(mode="json"))

    @app.get("/health", response_model=HealthResponse, tags=["system"], summary="Root liveness probe")
    def root_health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
        return HealthResponse(
            application=settings.APP_NAME,
            version=settings.APP_VERSION,
            environment=settings.APP_ENV,
        )

    app.include_router(system_router)
    app.include_router(dataset_router)
    app.include_router(research_router)
    app.include_router(db_router)
    app.include_router(evidence_router)
    app.include_router(ocr_router)
    app.include_router(models_router)
    app.include_router(intelligence_router)
    app.include_router(entities_router)
    app.include_router(graph_router)
    app.include_router(discrepancies_router)
    app.include_router(timeline_router)
    app.include_router(orchestration_router)
    app.include_router(verification_router)
    app.include_router(reports_router)
    app.include_router(annotations_router)
    app.include_router(auth_router)
    app.include_router(evaluation_router)
    app.include_router(experiments_router)
    app.include_router(cases_router)
    app.include_router(sandbox_router)
    return app


app = create_app()

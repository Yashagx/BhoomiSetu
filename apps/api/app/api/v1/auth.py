"""Session-based authentication routes (disabled in local mode, mandatory in AWS_HOSTED)."""

from __future__ import annotations

from typing import Annotated, Any

from app.configuration.dependencies import get_settings
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel

from core.auth import AuthService
from core.configuration.settings import Settings

auth_router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])
Config = Annotated[Settings, Depends(get_settings)]

_SESSION_COOKIE = "bhoomisetu_session"
_AUTH_INSTANCE: AuthService | None = None


def get_auth_service(settings: Settings) -> AuthService:
    global _AUTH_INSTANCE
    if _AUTH_INSTANCE is None:
        _AUTH_INSTANCE = AuthService(secret=settings.AUTH_SESSION_SECRET, ttl_hours=settings.AUTH_SESSION_TTL_HOURS)
        _AUTH_INSTANCE.bootstrap_admin_from_env()
    return _AUTH_INSTANCE


class LoginIn(BaseModel):
    email: str
    password: str


@auth_router.get("/status", summary="Authentication & deployment mode status")
def auth_status(settings: Config) -> dict[str, Any]:
    return {
        "auth_enabled": settings.AUTH_ENABLED,
        "deployment_environment": settings.DEPLOYMENT_ENVIRONMENT,
        "intelligence_mode": settings.INTELLIGENCE_MODE,
        "cloud_model_execution": settings.CLOUD_MODEL_EXECUTION,
        "public_signup_enabled": False,
    }


@auth_router.post("/login", summary="Authenticate and issue secure HTTP-only session cookie")
def login(payload: LoginIn, request: Request, response: Response, settings: Config) -> dict[str, Any]:
    svc = get_auth_service(settings)
    ip = request.client.host if request.client else "unknown"
    user, err = svc.authenticate(email=payload.email, password=payload.password, client_ip=ip)
    if err == "RATE_LIMITED":
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many failed login attempts. Try again later.")
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")
    token = svc.issue_session_token(user)
    response.set_cookie(
        key=_SESSION_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        secure=(settings.DEPLOYMENT_ENVIRONMENT == "AWS_HOSTED"),
        max_age=svc.ttl_seconds,
    )
    return {"user": user.model_dump(), "expires_in_seconds": svc.ttl_seconds}


@auth_router.post("/logout", summary="Clear session cookie")
def logout(response: Response) -> dict[str, Any]:
    response.delete_cookie(key=_SESSION_COOKIE)
    return {"logged_out": True}


@auth_router.get("/me", summary="Current authenticated user profile")
def me(request: Request, settings: Config) -> dict[str, Any]:
    if not settings.AUTH_ENABLED:
        return {
            "authenticated": False,
            "mode": "local_development",
            "user": None,
            "note": "Local development mode (authentication enforced when AUTH_ENABLED=true on hosted deployments).",
        }
    svc = get_auth_service(settings)
    token = request.cookies.get(_SESSION_COOKIE)
    user = svc.verify_session_token(token)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return {"authenticated": True, "user": user.model_dump()}

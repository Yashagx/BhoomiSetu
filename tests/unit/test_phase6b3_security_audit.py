"""Phase 6B.3 pre-deployment security & RBAC audit tests."""

from __future__ import annotations

from app.main import create_app
from fastapi.testclient import TestClient

from core.auth import AuthService
from core.configuration.settings import Settings


def test_hosted_auth_blocks_anonymous_me_and_enforces_logout() -> None:
    cfg = Settings(
        DEPLOYMENT_ENVIRONMENT="AWS_HOSTED",
        INTELLIGENCE_MODE="STANDARD",
        CLOUD_MODEL_EXECUTION="DISABLED",
        AUTH_ENABLED=True,
        AUTH_SESSION_SECRET="phase6b3-test-secret-only-not-production",
        ALLOW_PUBLIC_SIGNUP=False,
        AWS_EXECUTION_ENABLED=False,
    )
    client = TestClient(create_app(cfg))

    # Auth status truthful & public signup disabled
    st = client.get("/api/v1/auth/status")
    assert st.status_code == 200
    assert st.json()["auth_enabled"] is True
    assert st.json()["public_signup_enabled"] is False
    assert st.json()["cloud_model_execution"] == "DISABLED"

    # Anonymous /me must be rejected with 401 in hosted mode
    assert client.get("/api/v1/auth/me").status_code == 401

    # Invalid login rejected
    assert client.post("/api/v1/auth/login", json={"email": "x@y.com", "password": "bad"}).status_code == 401

    # Logout clears cookie safely
    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 200
    assert out.json()["logged_out"] is True


def test_rbac_matrix_all_four_roles() -> None:
    svc = AuthService(secret="phase6b3-rbac-test-secret")
    admin = svc.register_user(user_id="a", email="a@ex.com", display_name="A", role="ADMINISTRATOR", password="Password!123")
    inv = svc.register_user(user_id="i", email="i@ex.com", display_name="I", role="INVESTIGATOR", password="Password!123", allowed_case_ids=["c1"])
    rev = svc.register_user(user_id="r", email="r@ex.com", display_name="R", role="REVIEWER", password="Password!123", allowed_case_ids=["c1"])
    view = svc.register_user(user_id="v", email="v@ex.com", display_name="V", role="VIEWER", password="Password!123", allowed_case_ids=["c1"])

    assert svc.has_permission(admin, "manage_users") and svc.has_permission(admin, "view_financials")
    assert svc.has_permission(inv, "write") and not svc.has_permission(inv, "admin")
    assert svc.has_permission(rev, "review") and not svc.has_permission(rev, "write")
    assert svc.has_permission(view, "read") and not svc.has_permission(view, "write") and not svc.has_permission(view, "export")
    assert svc.can_access_case(inv, "c1") and not svc.can_access_case(inv, "c2")
    assert svc.can_access_case(admin, "c2")

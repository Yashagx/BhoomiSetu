"""Phase 6B.2 unit tests: auth/RBAC, rate limit, session expiry, transfer preview, and mode separation."""

from __future__ import annotations

from core.auth import AuthService, preview_data_transfer
from core.configuration.settings import Settings


def test_hosting_and_intelligence_mode_separation_defaults() -> None:
    s = Settings()
    assert s.DEPLOYMENT_ENVIRONMENT == "LOCAL"
    assert s.INTELLIGENCE_MODE == "STANDARD"
    assert s.CLOUD_MODEL_EXECUTION == "DISABLED"
    assert s.AWS_EXECUTION_ENABLED is False
    assert s.ALLOW_PUBLIC_SIGNUP is False


def test_auth_pbkdf2_rbac_rate_limit_and_case_isolation() -> None:
    svc = AuthService(secret="test-secret-only-not-prod", ttl_hours=1, max_attempts_per_window=3)
    user = svc.register_user(
        user_id="u1",
        email="inv@example.com",
        display_name="Investigator One",
        role="INVESTIGATOR",
        password="StrongPassword!123",
        allowed_case_ids=["case-1"],
    )
    ok_user, err = svc.authenticate(email="inv@example.com", password="StrongPassword!123", client_ip="1.2.3.4")
    assert ok_user is not None and err is None
    assert svc.has_permission(ok_user, "write") is True
    assert svc.has_permission(ok_user, "admin") is False
    assert svc.can_access_case(ok_user, "case-1") is True
    assert svc.can_access_case(ok_user, "case-2") is False

    tok = svc.issue_session_token(user)
    assert svc.verify_session_token(tok) is not None
    assert svc.verify_session_token(tok + "tampered") is None

    for _ in range(3):
        bad, b_err = svc.authenticate(email="inv@example.com", password="wrong", client_ip="9.9.9.9")
        assert bad is None and b_err == "INVALID_CREDENTIALS"
    blocked, r_err = svc.authenticate(email="inv@example.com", password="wrong", client_ip="9.9.9.9")
    assert blocked is None and r_err == "RATE_LIMITED"


def test_transfer_preview_masks_pii_and_never_transmits() -> None:
    out = preview_data_transfer(
        text="Owner test@example.com phone 9876543210 id 1234 5678 9012 Survey 125",
        mask_pii=True,
    )
    assert out["transmitted"] is False
    assert out["cross_region_routing_enabled"] is False
    assert out["redaction_counts"]["emails"] == 1
    assert out["redaction_counts"]["phones"] == 1
    assert out["redaction_counts"]["id_like_numbers"] == 1
    assert "test@example.com" not in out["preview_text"]
    assert "9876543210" not in out["preview_text"]

"""Stdlib PBKDF2-SHA256 authentication, signed sessions, RBAC, rate limiting, and transfer redaction preview."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from collections import defaultdict
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel

AppRole = Literal["ADMINISTRATOR", "INVESTIGATOR", "REVIEWER", "VIEWER"]

ROLE_PERMISSIONS: dict[AppRole, set[str]] = {
    "ADMINISTRATOR": {"read", "write", "review", "admin", "export", "manage_users", "view_financials"},
    "INVESTIGATOR": {"read", "write", "export"},
    "REVIEWER": {"read", "review", "export"},
    "VIEWER": {"read"},
}

_PBKDF2_ITERS = 210_000
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+91[\s-]?)?[6-9]\d{9}\b")
_ID_NUM_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")


class AuthUser(BaseModel):
    user_id: str
    email: str
    display_name: str
    role: AppRole
    allowed_case_ids: list[str] | None = None  # None means unrestricted (admin)


def hash_password(password: str, salt: bytes | None = None) -> str:
    s = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), s, _PBKDF2_ITERS)
    return f"pbkdf2_sha256${_PBKDF2_ITERS}${base64.b64encode(s).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algo, iters_s, salt_b64, dk_b64 = encoded.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iters = int(iters_s)
        salt = base64.b64decode(salt_b64.encode())
        expected = base64.b64decode(dk_b64.encode())
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


class AuthService:
    """Lightweight session & RBAC service; zero hardcoded passwords."""

    def __init__(self, *, secret: str | None = None, ttl_hours: int = 12, max_attempts_per_window: int = 5, window_seconds: int = 300) -> None:
        self._secret = (secret or secrets.token_urlsafe(32)).encode("utf-8")
        self.ttl_seconds = ttl_hours * 3600
        self.max_attempts = max_attempts_per_window
        self.window_seconds = window_seconds
        self._users: dict[str, tuple[AuthUser, str]] = {}
        self._attempts: dict[str, list[float]] = defaultdict(list)

    def register_user(self, *, user_id: str, email: str, display_name: str, role: AppRole, password: str, allowed_case_ids: list[str] | None = None) -> AuthUser:
        norm = email.strip().lower()
        user = AuthUser(user_id=user_id, email=norm, display_name=display_name, role=role, allowed_case_ids=allowed_case_ids)
        self._users[norm] = (user, hash_password(password))
        return user

    def bootstrap_admin_from_env(self) -> AuthUser | None:
        email = os.environ.get("BHOOMISETU_ADMIN_EMAIL", "").strip()
        password = os.environ.get("BHOOMISETU_ADMIN_PASSWORD", "")
        if not email or len(password) < 10:
            return None
        return self.register_user(
            user_id="admin-bootstrap",
            email=email,
            display_name="Platform Administrator",
            role="ADMINISTRATOR",
            password=password,
            allowed_case_ids=None,
        )

    def _is_rate_limited(self, key: str) -> bool:
        now = time.time()
        recent = [t for t in self._attempts[key] if now - t <= self.window_seconds]
        self._attempts[key] = recent
        return len(recent) >= self.max_attempts

    def authenticate(self, *, email: str, password: str, client_ip: str = "unknown") -> tuple[AuthUser | None, str | None]:
        key = f"{client_ip}:{email.strip().lower()}"
        if self._is_rate_limited(key):
            return None, "RATE_LIMITED"
        entry = self._users.get(email.strip().lower())
        if entry is None or not verify_password(password, entry[1]):
            self._attempts[key].append(time.time())
            return None, "INVALID_CREDENTIALS"
        self._attempts.pop(key, None)
        return entry[0], None

    def issue_session_token(self, user: AuthUser) -> str:
        payload = {
            "sub": user.user_id,
            "email": user.email,
            "name": user.display_name,
            "role": user.role,
            "cases": user.allowed_case_ids,
            "exp": int(time.time()) + self.ttl_seconds,
            "nonce": secrets.token_hex(8),
        }
        raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).rstrip(b"=")
        sig = hmac.new(self._secret, raw, hashlib.sha256).digest()
        sig_b64 = base64.urlsafe_b64encode(sig).rstrip(b"=")
        return f"{raw.decode()}.{sig_b64.decode()}"

    def verify_session_token(self, token: str | None) -> AuthUser | None:
        if not token or "." not in token:
            return None
        try:
            raw_s, sig_s = token.split(".", 1)
            expected = base64.urlsafe_b64encode(hmac.new(self._secret, raw_s.encode(), hashlib.sha256).digest()).rstrip(b"=")
            if not hmac.compare_digest(expected, sig_s.encode()):
                return None
            padded = raw_s + "=" * (-len(raw_s) % 4)
            data = json.loads(base64.urlsafe_b64decode(padded.encode()).decode("utf-8"))
            if int(data.get("exp", 0)) < int(time.time()):
                return None
            return AuthUser(
                user_id=str(data["sub"]),
                email=str(data["email"]),
                display_name=str(data["name"]),
                role=data["role"],
                allowed_case_ids=data.get("cases"),
            )
        except (ValueError, KeyError, TypeError):
            return None

    @staticmethod
    def has_permission(user: AuthUser, permission: str) -> bool:
        return permission in ROLE_PERMISSIONS.get(user.role, set())

    @staticmethod
    def can_access_case(user: AuthUser, case_id: str) -> bool:
        return user.allowed_case_ids is None or case_id in user.allowed_case_ids


def preview_data_transfer(
    *,
    text: str,
    model_id: str = "amazon.nova-micro-v1:0",
    region: str = "ap-south-1",
    mask_pii: bool = True,
    max_output_tokens: int = 360,
) -> dict[str, Any]:
    """Local-only privacy & cost preview before any future managed AI call (zero network)."""
    redacted = text
    redactions = {"emails": 0, "phones": 0, "id_like_numbers": 0}
    if mask_pii:
        redacted, redactions["emails"] = _EMAIL_RE.subn("[REDACTED_EMAIL]", redacted)
        redacted, redactions["phones"] = _PHONE_RE.subn("[REDACTED_PHONE]", redacted)
        redacted, redactions["id_like_numbers"] = _ID_NUM_RE.subn("[REDACTED_ID]", redacted)
    est_in_tokens = max(1, len(redacted) // 3)  # conservative for mixed Indic scripts
    # Reference Nova Micro rate
    est_cost = (Decimal(est_in_tokens) / Decimal(1_000_000)) * Decimal("0.035") + (Decimal(max_output_tokens) / Decimal(1_000_000)) * Decimal("0.140")
    return {
        "destination_service": "Amazon Bedrock (DISABLED_BY_POLICY)",
        "model_id": model_id,
        "source_region": region,
        "cross_region_routing_enabled": False,
        "original_chars": len(text),
        "payload_chars": len(redacted),
        "estimated_input_tokens": est_in_tokens,
        "max_output_tokens": max_output_tokens,
        "estimated_max_cost_usd": f"{est_cost:.6f}",
        "masking_applied": mask_pii,
        "redaction_counts": redactions,
        "preview_text": redacted[:600],
        "warning": "Automated masking is best-effort only; review content manually before authorizing any future external transfer.",
        "transmitted": False,
    }

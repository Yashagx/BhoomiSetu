"""API integration tests for BhoomiSetu AI FastAPI foundation."""

from __future__ import annotations

from pathlib import Path

from app.main import create_app
from fastapi.testclient import TestClient

from core.configuration.settings import Settings


def _make_client(tmp_path: Path) -> TestClient:
    cfg = Settings(
        _env_file=None,
        APP_ENV="test",
        LOCAL_STORAGE_PATH=str(tmp_path / "store"),
        DATABASE_URL=None,
        AWS_EXECUTION_ENABLED=False,
    )
    return TestClient(create_app(settings_override=cfg))


def test_health_and_request_id(tmp_path: Path):
    client = _make_client(tmp_path)
    r = client.get("/health", headers={"X-Request-ID": "req-test-123"})
    assert r.status_code == 200
    assert r.headers["X-Request-ID"] == "req-test-123"
    data = r.json()
    assert data["status"] == "ok"
    assert data["application"] == "BhoomiSetu AI"

    r2 = client.get("/api/v1/health")
    assert r2.status_code == 200
    assert r2.headers.get("X-Request-ID")


def test_readiness_truthful_status(tmp_path: Path):
    client = _make_client(tmp_path)
    r = client.get("/api/v1/ready")
    assert r.status_code == 200
    body = r.json()
    assert body["ready"] is True
    by_name = {c["name"]: c["status"] for c in body["components"]}
    assert by_name["local_storage"] == "ready"
    assert by_name["llm_provider"] == "mock"
    assert by_name["ocr_provider"] == "mock"
    assert by_name["database"] == "not_configured"
    assert by_name["aws_execution"] == "disabled"


def test_system_status_and_capabilities(tmp_path: Path):
    client = _make_client(tmp_path)
    r = client.get("/api/v1/system/status")
    assert r.status_code == 200
    body = r.json()
    assert body["backend"] == "online"
    assert body["aws_execution"] is False
    assert body["aws_project_budget_usd"] == 120.0
    assert body["aws_protected_reserve_usd"] == 80.0
    assert body["aws_out_of_pocket_allowed"] is False
    assert body["llm_provider"] == "mock"
    assert body["ocr_provider"] == "mock"
    assert body["storage_provider"] == "local"
    assert body["database_status"] == "not_configured"
    assert "DATABASE_URL" not in body
    assert "AWS_PROFILE" not in body

    cap = client.get("/api/v1/system/capabilities")
    assert cap.status_code == 200
    statuses = {c["id"]: c["status"] for c in cap.json()["capabilities"]}
    assert statuses["platform_foundation"] == "implemented"
    assert statuses["multilingual_ocr"] == "mock"
    assert statuses["evaluation_centre"] == "implemented"
    assert statuses["news_geospatial"] == "deferred"


def test_cors_and_error_format(tmp_path: Path):
    client = _make_client(tmp_path)
    r = client.options(
        "/api/v1/system/status",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"

    nf = client.get("/api/v1/does-not-exist")
    assert nf.status_code == 404
    err = nf.json()
    assert err["error_code"] == "HTTP_404"
    assert "request_id" in err

"""Regression tests for Dataset Explorer production resilience (no unhandled 500 on missing dataset)."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
API_DIR = ROOT / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.main import create_app

from core.configuration.settings import Settings


def test_missing_dataset_returns_503_not_500(tmp_path: Path) -> None:
    cfg = Settings(
        APP_ENV="production",
        DEPLOYMENT_ENVIRONMENT="AWS_HOSTED",
        RESEARCH_MODE_ENABLED=False,
        AUTH_ENABLED=False,
        DATASET_ROOT=str(tmp_path / "missing-ref-data"),
        DATASET_MANIFEST_PATH="datasets/manifests/dataset_manifest_v1.0.0.json",
    )
    client = TestClient(create_app(settings_override=cfg))
    for path in (
        "/api/v1/datasets/summary",
        "/api/v1/datasets/cases",
        "/api/v1/datasets/documents",
        "/api/v1/datasets/integrity",
    ):
        resp = client.get(path)
        assert resp.status_code == 503, f"Expected 503 for {path}, got {resp.status_code}: {resp.text}"
        body = resp.json()
        assert "An unexpected server error occurred" not in body.get("message", "")
        assert "reference dataset is currently unavailable" in body.get("message", "").lower()


def test_configured_reference_dataset_returns_25_docs_without_research_mode() -> None:
    cfg = Settings(
        APP_ENV="production",
        DEPLOYMENT_ENVIRONMENT="AWS_HOSTED",
        RESEARCH_MODE_ENABLED=False,
        AUTH_ENABLED=False,
        DATASET_ROOT=str(ROOT),
        DATASET_MANIFEST_PATH="datasets/manifests/dataset_manifest_v1.0.0.json",
    )
    client = TestClient(create_app(settings_override=cfg))
    s = client.get("/api/v1/datasets/summary")
    assert s.status_code == 200
    assert s.json()["total_documents"] == 25
    assert s.json()["total_cases"] == 5
    assert len(s.json()["states"]) == 5

    d = client.get("/api/v1/datasets/documents?limit=100")
    assert d.status_code == 200
    assert d.json()["total"] == 25
    assert len(d.json()["documents"]) == 25

    # Ground-truth annotation endpoints MUST stay isolated (403) when RESEARCH_MODE_ENABLED=false
    ann = client.get("/api/v1/research/annotations/summary")
    assert ann.status_code == 403

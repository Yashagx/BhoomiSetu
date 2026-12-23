"""API tests for dataset explorer, previews, thumbnails, and ground-truth isolation."""

from __future__ import annotations

from pathlib import Path

from app.main import create_app
from fastapi.testclient import TestClient

from core.configuration.settings import Settings

REPO_ROOT = Path(__file__).resolve().parents[3]


def _client(research_mode: bool = False) -> TestClient:
    cfg = Settings(
        _env_file=None,
        APP_ENV="test",
        DATASET_ROOT=str(REPO_ROOT),
        RESEARCH_MODE_ENABLED=research_mode,
        AWS_EXECUTION_ENABLED=False,
    )
    return TestClient(create_app(settings_override=cfg))


def test_public_dataset_summary_and_no_gt_leakage():
    c = _client(research_mode=False)
    r = c.get("/api/v1/datasets/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["total_documents"] == 25
    assert body["total_cases"] == 5
    assert body["integrity_status"] == "valid"

    docs_res = c.get("/api/v1/datasets/documents?state=West%20Bengal")
    assert docs_res.status_code == 200
    assert docs_res.json()["total"] == 5
    sample = docs_res.json()["documents"][0]
    assert "relative_path" not in sample
    assert "notes" not in sample  # no candidate discrepancy leakage in public API
    assert "ground_truth" not in sample


def test_filtering_search_preview_thumbnail_and_404():
    c = _client(research_mode=False)
    s = c.get("/api/v1/datasets/documents?search=Patta")
    assert s.status_code == 200 and s.json()["total"] >= 1

    lang = c.get("/api/v1/datasets/documents?language=mr")
    assert lang.status_code == 200 and lang.json()["total"] == 5

    prev = c.get("/api/v1/datasets/documents/DOC-TN-001/preview")
    assert prev.status_code == 200 and prev.headers["content-type"] == "image/png"

    th = c.get("/api/v1/datasets/documents/DOC-WB-001/thumbnail")
    assert th.status_code == 200 and th.headers["content-type"] == "image/webp"

    assert c.get("/api/v1/datasets/documents/../../etc/passwd").status_code in (404, 422)
    assert c.get("/api/v1/datasets/documents/NO-SUCH-DOC").status_code == 404

    case_res = c.get("/api/v1/datasets/cases/CASE-MH-001")
    assert case_res.status_code == 200 and len(case_res.json()["documents"]) == 5


def test_research_endpoints_blocked_when_disabled():
    c = _client(research_mode=False)
    assert c.get("/api/v1/research/annotations/summary").status_code == 403
    assert c.get("/api/v1/research/annotations/DOC-TN-001").status_code == 403
    assert c.get("/api/v1/research/discrepancies").status_code == 403


def test_research_endpoints_and_no_unreviewed_human_verified():
    c = _client(research_mode=True)
    sm = c.get("/api/v1/research/annotations/summary")
    assert sm.status_code == 200
    assert sm.json()["total_documents"] == 25
    assert sm.json()["human_verified_count"] == 0
    assert sm.json()["candidate_discrepancy_count"] == 9

    ann = c.get("/api/v1/research/annotations/DOC-MH-003")
    assert ann.status_code == 200
    assert ann.json()["evidence_references"][0]["bounding_box"] is None

    # Refuse HUMAN_VERIFIED without reviewer name
    bad = c.post(
        "/api/v1/research/annotations/DOC-TN-001/review",
        json={
            "field_id": "FLD-DOC-TN-001-SUMMARY",
            "verification_status": "HUMAN_VERIFIED",
            "reviewer": "",
        },
    )
    assert bad.status_code == 422

    disc = c.get("/api/v1/research/discrepancies?case_id=CASE-WB-001")
    assert disc.status_code == 200 and disc.json()["total"] == 2

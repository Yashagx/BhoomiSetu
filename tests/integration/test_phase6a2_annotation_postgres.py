"""Phase 6A.2 PostgreSQL integration test: 25 scaffolds, 50 pairs, blind/assisted provenance, freeze."""

from __future__ import annotations

from app.main import create_app
from fastapi.testclient import TestClient


def test_phase6a2_annotation_lifecycle_postgres(config) -> None:
    cfg = config.model_copy(update={"RESEARCH_MODE_ENABLED": True, "AWS_EXECUTION_ENABLED": False})
    client = TestClient(create_app(cfg))

    s = client.get("/api/v1/research/gt/annotations/summary")
    assert s.status_code == 200
    assert s.json()["total_documents"] == 25
    assert s.json()["total_cases"] == 5
    assert s.json()["comparison_pairs_total"] == 50
    assert s.json()["human_verified_count"] == 0

    docs = client.get("/api/v1/research/gt/annotations/documents?blind=true")
    assert docs.status_code == 200
    assert len(docs.json()) == 25
    doc0 = docs.json()[0]
    assert doc0["relative_path"] == ""  # hidden in blind mode

    # Save independent draft + stale 409 check
    save1 = client.post(
        f"/api/v1/research/gt/annotations/documents/{doc0['document_id']}/save",
        json={"expected_revision": 1, "classification_data": {"document_type": "ownership_record"}, "status": "DRAFT"},
    )
    assert save1.status_code == 200
    assert save1.json()["provenance_origin"] == "INDEPENDENT"
    assert save1.json()["revision"] == 2

    stale = client.post(
        f"/api/v1/research/gt/annotations/documents/{doc0['document_id']}/save",
        json={"expected_revision": 1, "status": "DRAFT"},
    )
    assert stale.status_code == 409

    # Assisted exposure permanently sets ASSISTED provenance (cannot masquerade as independent)
    save2 = client.post(
        f"/api/v1/research/gt/annotations/documents/{doc0['document_id']}/save",
        json={"expected_revision": 2, "assistance_exposed": True, "status": "HUMAN_ANNOTATED_INDEPENDENT"},
    )
    assert save2.status_code == 200
    assert save2.json()["status"] == "HUMAN_REVIEWED_ASSISTED"
    assert save2.json()["provenance_origin"] == "ASSISTED"

    # Comparison pairs
    pairs = client.get("/api/v1/research/gt/annotations/comparisons")
    assert pairs.status_code == 200
    assert len(pairs.json()) == 50

    # Quality audit
    qa = client.get("/api/v1/research/gt/annotations/quality")
    assert qa.status_code == 200
    assert qa.json()["documents_checked"] == 25

    # Freeze disposable test-only GT release (does NOT freeze live rows)
    fr = client.post("/api/v1/research/gt/ground-truth/freeze", json={"version_tag": "GT-TEST-0.1", "is_test_only": True})
    assert fr.status_code == 200
    assert fr.json()["included_documents"] == 1

    exp = client.get("/api/v1/research/gt/ground-truth/export?version_tag=GT-TEST-0.1")
    assert exp.status_code == 200
    assert exp.json()["version_tag"] == "GT-TEST-0.1"

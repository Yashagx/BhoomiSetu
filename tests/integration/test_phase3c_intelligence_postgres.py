"""Phase 3C PostgreSQL integration tests: intelligence persistence, cache, human review revisions, isolation, export."""

from __future__ import annotations

import io
import os
from pathlib import Path

from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont


def _make_png(text: str) -> bytes:
    img = Image.new("RGB", (900, 200), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 34)
    except OSError:
        font = ImageFont.load_default()
    draw.text((25, 70), text, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_phase3c_intelligence_apis_review_isolation_and_export(config) -> None:
    tessdata = str(Path(os.environ.get("LOCALAPPDATA", "")) / "BhoomiSetu" / "tesseract" / "tessdata")
    cfg = config.model_copy(
        update={
            "OCR_PROVIDER": "tesseract",
            "OCR_ENABLED": True,
            "TESSDATA_PREFIX": tessdata,
            "LLM_PROVIDER": "mock",
            "AWS_EXECUTION_ENABLED": False,
        }
    )
    client = TestClient(create_app(cfg))

    c1 = client.post("/api/v1/cases", json={"title": "Intel Case 1", "state": "Tamil Nadu", "district": "Chennai"}).json()["id"]
    c2 = client.post("/api/v1/cases", json={"title": "Intel Case 2", "state": "Karnataka", "district": "Mysuru"}).json()["id"]

    up = client.post(
        f"/api/v1/cases/{c1}/documents",
        data={"document_type": "ownership_record"},
        files={"file": ("patta_test.png", _make_png("Survey No. 125/3 Extent 1.25 acres"), "image/png")},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    ocr = client.post(
        f"/api/v1/documents/{doc_id}/ocr",
        json={"languages": "eng", "preprocessing_profile": "minimal", "run_sync": True},
    )
    assert ocr.status_code == 200

    # Run deterministic intelligence
    r1 = client.post(
        f"/api/v1/documents/{doc_id}/intelligence",
        json={"execution_mode": "deterministic_only"},
    )
    assert r1.status_code == 200
    run1 = r1.json()
    assert run1["status"] == "COMPLETED"
    assert run1["cache_hit"] is False
    assert len(run1["fields"]) >= 1

    # Cache hit on repeat
    r2 = client.post(
        f"/api/v1/documents/{doc_id}/intelligence",
        json={"execution_mode": "deterministic_only"},
    )
    assert r2.status_code == 200
    assert r2.json()["id"] == run1["id"]
    assert r2.json()["cache_hit"] is True

    # Cross-case isolation
    assert client.get(f"/api/v1/documents/{doc_id}/intelligence?case_id={c2}").status_code == 404
    assert client.get(f"/api/v1/intelligence/runs/{run1['id']}?case_id={c2}").status_code == 404

    # Human field review + revision conflict guard + history
    fid = run1["fields"][0]["id"]
    rev1 = client.post(
        f"/api/v1/intelligence/fields/{fid}/review?case_id={c1}",
        json={"action": "CORRECT", "expected_revision": 1, "new_value": "125/3A", "reason": "Verified visually"},
    )
    assert rev1.status_code == 200
    assert rev1.json()["field"]["review_status"] == "HUMAN_CORRECTED"
    assert rev1.json()["field"]["revision"] == 2

    conflict = client.post(
        f"/api/v1/intelligence/fields/{fid}/review?case_id={c1}",
        json={"action": "CONFIRM", "expected_revision": 1},
    )
    assert conflict.status_code == 409

    ev = client.get(f"/api/v1/intelligence/fields/{fid}/evidence?case_id={c1}")
    assert ev.status_code == 200
    assert len(ev.json()["review_history"]) == 1

    # Case summary & sanitized export
    summary = client.get(f"/api/v1/cases/{c1}/intelligence/summary")
    assert summary.status_code == 200
    assert summary.json()["documents_processed"] == 1
    assert summary.json()["human_reviewed_candidates"] == 1

    exp = client.get(f"/api/v1/documents/{doc_id}/intelligence/export?case_id={c1}")
    assert exp.status_code == 200
    assert exp.json()["document_id"] == doc_id
    assert len(exp.json()["review_history"]) == 1

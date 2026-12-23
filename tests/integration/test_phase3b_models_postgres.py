"""Phase 3B PostgreSQL integration tests for model execution APIs, caching, isolation, and Bedrock guard."""

from __future__ import annotations

import io
import os
from pathlib import Path

from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont


def _make_png(text: str) -> bytes:
    img = Image.new("RGB", (800, 180), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 38)
    except OSError:
        font = ImageFont.load_default()
    draw.text((30, 60), text, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_model_apis_cache_isolation_and_bedrock_disabled(config) -> None:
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

    st = client.get("/api/v1/models/status")
    assert st.status_code == 200
    assert st.json()["aws_execution_enabled"] is False
    assert "disabled" in st.json()["bedrock"]["status_label"].lower()

    assert client.get("/api/v1/models/providers").status_code == 200
    assert client.get("/api/v1/models/available").status_code == 200
    assert len(client.get("/api/v1/models/capabilities").json()) == 3

    c1 = client.post("/api/v1/cases", json={"title": "LLM Case 1", "state": "Tamil Nadu", "district": "Chennai"}).json()["id"]
    c2 = client.post("/api/v1/cases", json={"title": "LLM Case 2", "state": "Karnataka", "district": "Mysuru"}).json()["id"]

    up = client.post(
        f"/api/v1/cases/{c1}/documents",
        data={"document_type": "ownership_record"},
        files={"file": ("llm_test.png", _make_png("SURVEY 57/2AA"), "image/png")},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    ocr_resp = client.post(
        f"/api/v1/documents/{doc_id}/ocr",
        json={"languages": "eng", "preprocessing_profile": "minimal", "run_sync": True},
    )
    assert ocr_resp.status_code == 200
    ocr_run_id = ocr_resp.json()["id"]

    # Bedrock explicitly rejected with 503
    br = client.post(
        f"/api/v1/documents/{doc_id}/model-analysis",
        json={"ocr_run_id": ocr_run_id, "provider": "bedrock", "run_sync": True},
    )
    assert br.status_code == 503

    # Mock execution persists, caches, and respects force_reprocess
    m1 = client.post(
        f"/api/v1/documents/{doc_id}/model-analysis",
        json={"ocr_run_id": ocr_run_id, "provider": "mock", "run_sync": True},
    )
    assert m1.status_code == 200
    ex1 = m1.json()
    assert ex1["status"] == "COMPLETED"
    assert ex1["execution_mode"] == "mock"
    assert ex1["cache_hit"] is False

    m2 = client.post(
        f"/api/v1/documents/{doc_id}/model-analysis",
        json={"ocr_run_id": ocr_run_id, "provider": "mock", "run_sync": True},
    )
    assert m2.status_code == 200
    assert m2.json()["id"] == ex1["id"]
    assert m2.json()["cache_hit"] is True

    m3 = client.post(
        f"/api/v1/documents/{doc_id}/model-analysis",
        json={"ocr_run_id": ocr_run_id, "provider": "mock", "force_reprocess": True, "run_sync": True},
    )
    assert m3.status_code == 200
    assert m3.json()["id"] != ex1["id"]

    # Cross-case isolation
    assert client.get(f"/api/v1/model-executions/{ex1['id']}?case_id={c2}").status_code == 404
    assert len(client.get(f"/api/v1/documents/{doc_id}/model-executions?case_id={c1}").json()) == 2

"""Phase 3A PostgreSQL integration tests for OCR APIs, caching, corrections, and isolation."""

from __future__ import annotations

import io
import os
from pathlib import Path

from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont


def _make_png_bytes(text: str) -> bytes:
    img = Image.new("RGB", (800, 180), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 40)
    except OSError:
        font = ImageFont.load_default()
    draw.text((30, 60), text, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_ocr_lifecycle_cache_reprocess_corrections_and_isolation(config) -> None:
    tessdata = str(Path(os.environ.get("LOCALAPPDATA", "")) / "BhoomiSetu" / "tesseract" / "tessdata")
    cfg = config.model_copy(
        update={
            "OCR_PROVIDER": "tesseract",
            "OCR_ENABLED": True,
            "TESSDATA_PREFIX": tessdata,
        }
    )
    app = create_app(cfg)
    client = TestClient(app)

    # 1. Status & languages
    st = client.get("/api/v1/ocr/status")
    assert st.status_code == 200
    assert st.json()["available"] is True
    assert st.json()["is_mock"] is False

    langs = client.get("/api/v1/ocr/languages")
    assert langs.status_code == 200
    codes = {i["code"] for i in langs.json()["installed"]}
    assert {"eng", "tam", "kan", "mar", "tel", "ben"}.issubset(codes)

    # 2. Create two cases for isolation testing
    c1 = client.post("/api/v1/cases", json={"title": "OCR Case One", "state": "Tamil Nadu", "district": "Chennai"})
    assert c1.status_code == 201
    case1_id = c1.json()["id"]

    c2 = client.post("/api/v1/cases", json={"title": "OCR Case Two", "state": "Karnataka", "district": "Mysuru"})
    assert c2.status_code == 201
    case2_id = c2.json()["id"]

    # 3. Upload real PNG into case 1
    png = _make_png_bytes("SURVEY 57/2AA PATTA")
    up = client.post(
        f"/api/v1/cases/{case1_id}/documents",
        data={"document_type": "ownership_record"},
        files={"file": ("patta_test.png", png, "image/png")},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    # 4. Run real OCR synchronously
    r1 = client.post(
        f"/api/v1/documents/{doc_id}/ocr",
        json={"languages": "eng", "preprocessing_profile": "minimal", "run_sync": True},
    )
    assert r1.status_code == 200
    run1 = r1.json()
    assert run1["status"] == "COMPLETED"
    assert run1["is_mock"] is False
    assert run1["page_count"] == 1
    run1_id = run1["id"]

    # 5. Deterministic cache hit returns identical run ID
    r2 = client.post(
        f"/api/v1/documents/{doc_id}/ocr",
        json={"languages": "eng", "preprocessing_profile": "minimal", "run_sync": True},
    )
    assert r2.status_code == 200
    assert r2.json()["id"] == run1_id

    # 6. Forced reprocess creates a NEW run while preserving run1
    r3 = client.post(
        f"/api/v1/documents/{doc_id}/ocr",
        json={"languages": "eng", "preprocessing_profile": "minimal", "force_reprocess": True, "run_sync": True},
    )
    assert r3.status_code == 200
    assert r3.json()["id"] != run1_id

    runs_list = client.get(f"/api/v1/documents/{doc_id}/ocr/runs?case_id={case1_id}")
    assert runs_list.status_code == 200
    assert len(runs_list.json()) == 2

    # 7. Cross-case isolation: case 2 cannot access case 1 OCR run
    cross = client.get(f"/api/v1/ocr/runs/{run1_id}?case_id={case2_id}")
    assert cross.status_code == 404

    # 8. Inspect page words & save separate human correction without altering raw text
    page_resp = client.get(f"/api/v1/ocr/runs/{run1_id}/pages/1?case_id={case1_id}")
    assert page_resp.status_code == 200
    page_data = page_resp.json()
    assert page_data["word_count"] >= 2
    orig_raw = page_data["raw_text"]
    first_word = page_data["words"][0]

    corr = client.post(
        f"/api/v1/ocr/runs/{run1_id}/corrections",
        json={
            "page_number": 1,
            "word_identifier": first_word["word_identifier"],
            "corrected_value": "CORRECTED_TOKEN",
            "reason": "Verification test",
        },
    )
    assert corr.status_code == 201
    assert corr.json()["original_value"] == first_word["text"]

    page_after = client.get(f"/api/v1/ocr/runs/{run1_id}/pages/1?case_id={case1_id}").json()
    assert page_after["raw_text"] == orig_raw
    assert len(page_after["corrections"]) == 1

    # 9. Case-level OCR status reflects completed run
    cs = client.get(f"/api/v1/cases/{case1_id}/ocr/status")
    assert cs.status_code == 200
    assert cs.json()["total_eligible"] == 1
    assert cs.json()["completed"] == 1

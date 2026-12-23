"""Phase 5C PostgreSQL integration test: generate, idempotency, review + 409 stale, version compare, exports."""

from __future__ import annotations

import io
import os
from pathlib import Path

from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont


def _png(lines: list[str]) -> bytes:
    img = Image.new("RGB", (980, 260), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 30)
    except OSError:
        font = ImageFont.load_default()
    y = 30
    for line in lines:
        draw.text((20, y), line, fill="black", font=font)
        y += 50
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_phase5c_report_lifecycle_postgres(config) -> None:
    tessdata = str(Path(os.environ.get("LOCALAPPDATA", "")) / "BhoomiSetu" / "tesseract" / "tessdata")
    cfg = config.model_copy(
        update={
            "OCR_PROVIDER": "tesseract",
            "OCR_ENABLED": True,
            "TESSDATA_PREFIX": tessdata,
            "RESEARCH_MODE_ENABLED": True,
            "AWS_EXECUTION_ENABLED": False,
            "LLM_PROVIDER": "mock",
        }
    )
    client = TestClient(create_app(cfg))

    c1 = client.post("/api/v1/cases", json={"title": "Report Case A", "state": "Tamil Nadu", "district": "Chennai"}).json()["id"]
    c2 = client.post("/api/v1/cases", json={"title": "Report Case B", "state": "Karnataka", "district": "Mysuru"}).json()["id"]

    up = client.post(
        f"/api/v1/cases/{c1}/documents",
        files={"file": ("rpt_doc.png", _png(["Sale Deed dated 15/03/2024", "Survey No. 125/3 Extent 2.40 Acres"]), "image/png")},
        data={"document_type": "sale_deed"},
    )
    assert up.status_code in (200, 201)

    # Full BRAHMA + Critic run
    assert client.post(f"/api/v1/cases/{c1}/investigation/run", json={"execution_mode": "standard", "run_sync": True}).status_code == 200

    # Generate v1 + idempotent reuse
    r1 = client.post(f"/api/v1/cases/{c1}/reports/generate", json={"force_new_version": False})
    assert r1.status_code == 200
    assert r1.json()["version_number"] == 1
    rep1_id = r1.json()["id"]

    r1_dup = client.post(f"/api/v1/cases/{c1}/reports/generate", json={"force_new_version": False})
    assert r1_dup.status_code == 200
    assert r1_dup.json()["idempotent_reuse"] is True

    # Cross-case isolation
    assert client.get(f"/api/v1/cases/{c2}/reports/{rep1_id}").status_code == 404

    # Review + 409 stale revision
    rv = client.post(f"/api/v1/cases/{c1}/reports/{rep1_id}/review", json={"action": "ACKNOWLEDGE", "expected_revision": 1, "comment": "Checked"})
    assert rv.status_code == 200
    assert rv.json()["report"]["review_status"] == "ACKNOWLEDGED"
    assert client.post(f"/api/v1/cases/{c1}/reports/{rep1_id}/review", json={"action": "REOPEN", "expected_revision": 1}).status_code == 409

    # Force v2 + compare
    r2 = client.post(f"/api/v1/cases/{c1}/reports/generate", json={"force_new_version": True})
    assert r2.status_code == 200
    assert r2.json()["version_number"] == 2
    rep2_id = r2.json()["id"]
    cmp_r = client.get(f"/api/v1/cases/{c1}/reports/compare?report_a={rep1_id}&report_b={rep2_id}")
    assert cmp_r.status_code == 200
    assert cmp_r.json()["content_changed"] is False

    # Exports: JSON, CSV, printable HTML
    assert client.get(f"/api/v1/cases/{c1}/reports/{rep2_id}/export?format=json").status_code == 200
    assert client.get(f"/api/v1/cases/{c1}/reports/{rep2_id}/export?format=csv").status_code == 200
    html_r = client.get(f"/api/v1/cases/{c1}/reports/{rep2_id}/export?format=html")
    assert html_r.status_code == 200
    assert "<!DOCTYPE html>" in html_r.text

"""Phase 4D PostgreSQL integration tests: timeline run, cache, review + 409 stale, cross-case 404, export."""

from __future__ import annotations

import io
import os
from pathlib import Path

from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont


def _png_bytes(lines: list[str]) -> bytes:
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


def test_phase4d_timeline_lifecycle_postgres(config) -> None:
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

    c1 = client.post("/api/v1/cases", json={"title": "Timeline Case A", "state": "Tamil Nadu", "district": "Chennai"})
    assert c1.status_code == 201
    case_a = c1.json()["id"]

    c2 = client.post("/api/v1/cases", json={"title": "Timeline Case B", "state": "Karnataka", "district": "Mysuru"})
    assert c2.status_code == 201
    case_b = c2.json()["id"]

    up = client.post(
        f"/api/v1/cases/{case_a}/documents",
        files={"file": ("deed_a.png", _png_bytes(["Sale Deed dated 15/03/2024", "Survey No. 125/3 Extent 2.40 Acres"]), "image/png")},
        data={"document_type": "sale_deed"},
    )
    assert up.status_code in (200, 201)
    doc_id = up.json()["id"]

    ocr = client.post(
        f"/api/v1/documents/{doc_id}/ocr",
        json={"languages": "eng", "preprocessing_profile": "minimal", "run_sync": True},
    )
    assert ocr.status_code == 200

    intel = client.post(
        f"/api/v1/documents/{doc_id}/intelligence",
        json={"execution_mode": "deterministic_only"},
    )
    assert intel.status_code == 200

    # Run timeline
    r1 = client.post(f"/api/v1/cases/{case_a}/timeline/run", json={"force_reprocess": False})
    assert r1.status_code == 200
    assert r1.json()["cache_hit"] is False

    # Second run hits cache
    r2 = client.post(f"/api/v1/cases/{case_a}/timeline/run", json={"force_reprocess": False})
    assert r2.status_code == 200
    assert r2.json()["cache_hit"] is True

    # List timeline
    tl = client.get(f"/api/v1/cases/{case_a}/timeline")
    assert tl.status_code == 200
    dated = tl.json()["dated_events"]
    assert len(dated) >= 1
    ev_id = dated[0]["id"]

    # As-of query
    asof = client.get(f"/api/v1/cases/{case_a}/timeline/as-of?date=2024-12-31")
    assert asof.status_code == 200
    assert len(asof.json()["events_occurred_by_date"]) >= 1

    # Compare endpoint
    cmp_r = client.get(f"/api/v1/cases/{case_a}/timeline/compare?date_a=2024-03-01&date_b=2024-03-15")
    assert cmp_r.status_code == 200
    assert cmp_r.json()["relation"] == "BEFORE"

    # Cross-case isolation: Case B cannot read Case A's event
    cross = client.get(f"/api/v1/cases/{case_b}/timeline/events/{ev_id}")
    assert cross.status_code == 404

    # Review event + stale revision 409
    rev1 = client.post(
        f"/api/v1/cases/{case_a}/timeline/events/{ev_id}/review",
        json={"action": "CONFIRM_EVENT", "expected_revision": 1, "comment": "Verified date"},
    )
    assert rev1.status_code == 200
    assert rev1.json()["event"]["review_status"] == "CONFIRMED_EVENT"

    stale = client.post(
        f"/api/v1/cases/{case_a}/timeline/events/{ev_id}/review",
        json={"action": "REOPEN", "expected_revision": 1},
    )
    assert stale.status_code == 409

    # Export JSON and CSV
    ej = client.get(f"/api/v1/cases/{case_a}/timeline/export?format=json")
    assert ej.status_code == 200
    assert "events" in ej.json()

    ec = client.get(f"/api/v1/cases/{case_a}/timeline/export?format=csv")
    assert ec.status_code == 200
    assert "event_type" in ec.text

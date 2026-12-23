"""Phase 5A PostgreSQL integration tests: real BRAHMA E2E, cache reuse, review queue, cross-case 404, export."""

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


def test_phase5a_brahma_e2e_postgres(config) -> None:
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

    c1 = client.post("/api/v1/cases", json={"title": "BRAHMA Case A", "state": "Tamil Nadu", "district": "Chennai"})
    assert c1.status_code == 201
    case_a = c1.json()["id"]

    c2 = client.post("/api/v1/cases", json={"title": "BRAHMA Case B", "state": "Karnataka", "district": "Mysuru"})
    assert c2.status_code == 201
    case_b = c2.json()["id"]

    # Upload 2 dated fictional land records with differing area
    for i, lines in enumerate(
        [
            ["Sale Deed dated 15/03/2024", "Survey No. 125/3 Extent 2.40 Acres"],
            ["Patta Record dated 20/09/2024", "Survey No. 125/3 Extent 2.25 Acres"],
        ]
    ):
        up = client.post(
            f"/api/v1/cases/{case_a}/documents",
            files={"file": (f"brahma_{i}.png", _png(lines), "image/png")},
            data={"document_type": "ownership_record"},
        )
        assert up.status_code in (200, 201)

    # Run full BRAHMA workflow synchronously
    r1 = client.post(f"/api/v1/cases/{case_a}/investigation/run", json={"execution_mode": "standard", "run_sync": True})
    assert r1.status_code == 200
    assert r1.json()["status"] in {"COMPLETED", "PARTIAL"}
    run1_id = r1.json()["id"]

    # Status + stages + trace + results
    st = client.get(f"/api/v1/cases/{case_a}/investigation/status")
    assert st.status_code == 200
    assert st.json()["has_run"] is True
    assert len(st.json()["stages"]) == 10

    tr = client.get(f"/api/v1/cases/{case_a}/investigation/runs/{run1_id}/trace")
    assert tr.status_code == 200
    assert len(tr.json()) >= 5

    rq = client.get(f"/api/v1/cases/{case_a}/investigation/review-queue")
    assert rq.status_code == 200
    assert "items" in rq.json()

    # Cross-case isolation: Case B cannot read Case A's run
    cross = client.get(f"/api/v1/cases/{case_b}/investigation/runs/{run1_id}")
    assert cross.status_code == 404

    # Re-run incrementally (creates run 2 and compares)
    r2 = client.post(
        f"/api/v1/cases/{case_a}/investigation/run",
        json={"execution_mode": "incremental", "force_reprocess": True, "run_sync": True},
    )
    assert r2.status_code == 200
    run2_id = r2.json()["id"]

    cmp_r = client.get(f"/api/v1/cases/{case_a}/investigation/comparison?run_a={run1_id}&run_b={run2_id}")
    assert cmp_r.status_code == 200
    assert "deltas" in cmp_r.json()

    # Export JSON & CSV
    assert client.get(f"/api/v1/cases/{case_a}/investigation/export?format=json").status_code == 200
    assert client.get(f"/api/v1/cases/{case_a}/investigation/export?format=csv").status_code == 200

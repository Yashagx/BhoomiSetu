"""Phase 5B PostgreSQL integration test: BRAHMA+Critic E2E, cache, review + 409 stale, cross-case 404, exports."""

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


def test_phase5b_critic_e2e_postgres(config) -> None:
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

    c1 = client.post("/api/v1/cases", json={"title": "Critic Case A", "state": "Tamil Nadu", "district": "Chennai"})
    assert c1.status_code == 201
    case_a = c1.json()["id"]

    c2 = client.post("/api/v1/cases", json={"title": "Critic Case B", "state": "Karnataka", "district": "Mysuru"})
    assert c2.status_code == 201
    case_b = c2.json()["id"]

    for i, lines in enumerate(
        [
            ["Sale Deed dated 15/03/2024", "Survey No. 125/3 Extent 2.40 Acres"],
            ["Patta Record dated 20/09/2024", "Survey No. 125/3 Extent 2.25 Acres"],
        ]
    ):
        up = client.post(
            f"/api/v1/cases/{case_a}/documents",
            files={"file": (f"critic_{i}.png", _png(lines), "image/png")},
            data={"document_type": "ownership_record"},
        )
        assert up.status_code in (200, 201)

    # Full BRAHMA run now executes VerificationCriticAgent automatically!
    orch = client.post(f"/api/v1/cases/{case_a}/investigation/run", json={"execution_mode": "standard", "run_sync": True})
    assert orch.status_code == 200
    assert orch.json()["status"] in {"COMPLETED", "PARTIAL"}

    # Check Critic summary & cache hit on explicit re-call
    vr1 = client.post(f"/api/v1/cases/{case_a}/verification/run", json={"method": "method_c_full_critic"})
    assert vr1.status_code == 200
    assert vr1.json()["cache_hit"] is True

    flist = client.get(f"/api/v1/cases/{case_a}/verification/findings")
    assert flist.status_code == 200
    assert "items" in flist.json()

    if flist.json()["items"]:
        fv_id = flist.json()["items"][0]["id"]
        # Cross-case isolation
        assert client.get(f"/api/v1/cases/{case_b}/verification/findings/{fv_id}").status_code == 404
        # Human review + 409 stale revision
        rv = client.post(
            f"/api/v1/cases/{case_a}/verification/findings/{fv_id}/review",
            json={"action": "ACKNOWLEDGE", "expected_revision": 1, "comment": "Reviewed"},
        )
        assert rv.status_code == 200
        assert rv.json()["verification"]["review_status"] == "ACKNOWLEDGED"
        stale = client.post(
            f"/api/v1/cases/{case_a}/verification/findings/{fv_id}/review",
            json={"action": "REOPEN", "expected_revision": 1},
        )
        assert stale.status_code == 409

    assert client.get(f"/api/v1/cases/{case_a}/verification/export?format=json").status_code == 200
    assert client.get(f"/api/v1/cases/{case_a}/verification/export?format=csv").status_code == 200

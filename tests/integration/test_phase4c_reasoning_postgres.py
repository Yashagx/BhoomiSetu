"""Phase 4C PostgreSQL integration tests: reasoning run, cache, review concurrency, isolation, exports."""

from __future__ import annotations

import io
import os
from pathlib import Path

from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont


def _make_png(text: str) -> bytes:
    img = Image.new("RGB", (980, 220), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 32)
    except OSError:
        font = ImageFont.load_default()
    draw.text((20, 70), text, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_phase4c_reasoning_apis_review_isolation_and_export(config) -> None:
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

    c1 = client.post("/api/v1/cases", json={"title": "Reason Case 1", "state": "Maharashtra", "district": "Pune"}).json()["id"]
    c2 = client.post("/api/v1/cases", json={"title": "Reason Case 2", "state": "Karnataka", "district": "Mysuru"}).json()["id"]

    # Two distinct records with controlled 0.82 ha vs 0.84 ha difference
    texts = [
        "Doc A Survey No. 77/3 Extent 0.82 hectares",
        "Doc B Survey No. 77/3 Extent 0.84 hectares",
    ]
    for i, txt in enumerate(texts):
        up = client.post(
            f"/api/v1/cases/{c1}/documents",
            data={"document_type": "ownership_record"},
            files={"file": (f"r_doc_{i}.png", _make_png(txt), "image/png")},
        )
        assert up.status_code == 201
        did = up.json()["id"]
        assert client.post(f"/api/v1/documents/{did}/ocr", json={"languages": "eng", "preprocessing_profile": "minimal", "run_sync": True}).status_code == 200
        assert client.post(f"/api/v1/documents/{did}/intelligence", json={"execution_mode": "deterministic_only"}).status_code == 200

    # Run reasoning + cache hit
    r1 = client.post(f"/api/v1/cases/{c1}/reasoning/run", json={})
    assert r1.status_code == 200
    assert r1.json()["cache_hit"] is False
    r2 = client.post(f"/api/v1/cases/{c1}/reasoning/run", json={})
    assert r2.status_code == 200
    assert r2.json()["id"] == r1.json()["id"]
    assert r2.json()["cache_hit"] is True

    assert client.get(f"/api/v1/cases/{c1}/reasoning/summary").status_code == 200
    assert len(client.get(f"/api/v1/cases/{c1}/reasoning/runs").json()) == 1

    disc = client.get(f"/api/v1/cases/{c1}/discrepancies").json()
    assert disc["total"] >= 1
    fid = disc["items"][0]["id"]
    assert client.get(f"/api/v1/cases/{c1}/discrepancies/{fid}").status_code == 200
    assert client.get(f"/api/v1/cases/{c1}/discrepancies/{fid}/evidence").status_code == 200
    assert client.get(f"/api/v1/cases/{c1}/discrepancies/{fid}/explanation").status_code == 200

    # Cross-case isolation
    assert client.get(f"/api/v1/cases/{c2}/discrepancies/{fid}").status_code == 404

    # Review + optimistic concurrency + reopen
    rv1 = client.post(
        f"/api/v1/cases/{c1}/discrepancies/{fid}/review",
        json={"action": "CONFIRM_OBSERVATION", "expected_revision": 1, "comment": "Checked"},
    )
    assert rv1.status_code == 200
    assert rv1.json()["finding"]["review_status"] == "CONFIRMED_OBSERVATION"
    assert rv1.json()["finding"]["revision"] == 2
    assert client.post(
        f"/api/v1/cases/{c1}/discrepancies/{fid}/review",
        json={"action": "DISMISS", "expected_revision": 1},
    ).status_code == 409
    assert len(client.get(f"/api/v1/cases/{c1}/discrepancies/{fid}/history").json()) == 1

    # Exports
    assert client.get(f"/api/v1/cases/{c1}/discrepancies/export?format=json").status_code == 200
    assert client.get(f"/api/v1/cases/{c1}/discrepancies/export?format=csv").status_code == 200

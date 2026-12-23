"""Phase 4A PostgreSQL integration tests: entity resolution, caching, match review revisions, isolation."""

from __future__ import annotations

import io
import os
from pathlib import Path

from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont


def _make_png(text: str) -> bytes:
    img = Image.new("RGB", (900, 220), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 34)
    except OSError:
        font = ImageFont.load_default()
    draw.text((25, 65), text, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_phase4a_entity_apis_cache_review_and_isolation(config) -> None:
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

    c1 = client.post("/api/v1/cases", json={"title": "Entity Case 1", "state": "Tamil Nadu", "district": "Chennai"}).json()["id"]
    c2 = client.post("/api/v1/cases", json={"title": "Entity Case 2", "state": "Karnataka", "district": "Mysuru"}).json()["id"]

    # Upload 2 docs referencing the same survey number & owner
    doc_ids = []
    for i in range(2):
        txt = f"Record {i + 1} Owner: Ramesh Kumar Survey No. 125/3 Extent 1.25 acres"
        up = client.post(
            f"/api/v1/cases/{c1}/documents",
            data={"document_type": "ownership_record"},
            files={"file": (f"ent_doc_{i}.png", _make_png(txt), "image/png")},
        )
        assert up.status_code == 201
        did = up.json()["id"]
        doc_ids.append(did)
        assert client.post(f"/api/v1/documents/{did}/ocr", json={"languages": "eng", "preprocessing_profile": "minimal", "run_sync": True}).status_code == 200
        assert client.post(f"/api/v1/documents/{did}/intelligence", json={"execution_mode": "deterministic_only"}).status_code == 200

    # Resolve entities + cache hit
    r1 = client.post(f"/api/v1/cases/{c1}/entities/resolve", json={})
    assert r1.status_code == 200
    assert r1.json()["cache_hit"] is False
    r2 = client.post(f"/api/v1/cases/{c1}/entities/resolve", json={})
    assert r2.status_code == 200
    assert r2.json()["id"] == r1.json()["id"]
    assert r2.json()["cache_hit"] is True

    # Entities, mentions, relationships, matches
    ents = client.get(f"/api/v1/cases/{c1}/entities").json()
    assert ents["total"] >= 2
    eid = ents["items"][0]["id"]
    assert client.get(f"/api/v1/cases/{c1}/entities/{eid}").status_code == 200
    assert client.get(f"/api/v1/cases/{c1}/entities/{eid}/mentions").status_code == 200
    assert client.get(f"/api/v1/cases/{c1}/entities/{eid}/relationships").status_code == 200
    assert len(client.get(f"/api/v1/cases/{c1}/relationships").json()) >= 1

    # Cross-case isolation
    assert client.get(f"/api/v1/cases/{c2}/entities/{eid}").status_code == 404

    matches = client.get(f"/api/v1/cases/{c1}/entity-matches").json()
    assert len(matches) >= 1
    mid = matches[0]["id"]
    assert client.get(f"/api/v1/cases/{c2}/entity-matches/{mid}").status_code == 404

    # Human match review + optimistic concurrency + reopen
    rv1 = client.post(
        f"/api/v1/cases/{c1}/entity-matches/{mid}/review",
        json={"action": "CONFIRM_MATCH", "expected_revision": 1, "reason": "Same doc test"},
    )
    assert rv1.status_code == 200
    assert rv1.json()["match"]["match_status"] == "HUMAN_CONFIRMED_MATCH"
    assert rv1.json()["match"]["revision"] == 2

    # Conflict 409 on stale revision
    assert client.post(
        f"/api/v1/cases/{c1}/entity-matches/{mid}/review",
        json={"action": "REJECT_MATCH", "expected_revision": 1},
    ).status_code == 409

    rv2 = client.post(
        f"/api/v1/cases/{c1}/entity-matches/{mid}/review",
        json={"action": "REOPEN", "expected_revision": 2, "reason": "Re-checking"},
    )
    assert rv2.status_code == 200
    assert rv2.json()["match"]["revision"] == 3

    det = client.get(f"/api/v1/cases/{c1}/entity-matches/{mid}").json()
    assert len(det["review_history"]) == 2

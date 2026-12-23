"""Phase 4B PostgreSQL integration tests for Knowledge Graph APIs, path finder, case isolation, and exports."""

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


def test_phase4b_graph_apis_isolation_and_export(config) -> None:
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

    c1 = client.post("/api/v1/cases", json={"title": "Graph Case 1", "state": "Tamil Nadu", "district": "Chennai"}).json()["id"]
    c2 = client.post("/api/v1/cases", json={"title": "Graph Case 2", "state": "Karnataka", "district": "Mysuru"}).json()["id"]

    up = client.post(
        f"/api/v1/cases/{c1}/documents",
        data={"document_type": "ownership_record"},
        files={"file": ("graph_doc.png", _make_png("Owner: Ramesh Kumar Survey No. 125/3 Extent 1.25 acres"), "image/png")},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]
    assert client.post(f"/api/v1/documents/{doc_id}/ocr", json={"languages": "eng", "preprocessing_profile": "minimal", "run_sync": True}).status_code == 200
    assert client.post(f"/api/v1/documents/{doc_id}/intelligence", json={"execution_mode": "deterministic_only"}).status_code == 200
    assert client.post(f"/api/v1/cases/{c1}/entities/resolve", json={}).status_code == 200

    g = client.get(f"/api/v1/cases/{c1}/graph")
    assert g.status_code == 200
    body = g.json()
    assert body["statistics"]["total_nodes"] >= 2
    assert body["statistics"]["total_relationships"] >= 1

    assert client.get(f"/api/v1/cases/{c1}/graph/summary").status_code == 200
    nid = body["nodes"][0]["node_id"]
    eid = body["edges"][0]["edge_id"]
    assert client.get(f"/api/v1/cases/{c1}/graph/nodes/{nid}").status_code == 200
    assert client.get(f"/api/v1/cases/{c1}/graph/edges/{eid}").status_code == 200
    assert client.get(f"/api/v1/cases/{c1}/graph/evidence/{eid}").status_code == 200
    assert client.get(f"/api/v1/cases/{c1}/graph/neighbourhood?node_id={nid}&depth=1").status_code == 200
    assert client.get(f"/api/v1/cases/{c1}/graph/search?q=Ramesh").status_code == 200

    # Strict cross-case isolation
    assert client.get(f"/api/v1/cases/{c2}/graph/nodes/{nid}").status_code == 404
    assert client.get(f"/api/v1/cases/{c2}/graph/edges/{eid}").status_code == 404

    # Exports
    ej = client.get(f"/api/v1/cases/{c1}/graph/export?format=json")
    assert ej.status_code == 200 and "nodes" in ej.json()
    ec = client.get(f"/api/v1/cases/{c1}/graph/export?format=csv")
    assert ec.status_code == 200 and "edge_id,source_node_id" in ec.text

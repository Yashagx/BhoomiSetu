"""Phase 2B synthetic fixture tests. All application writes target disposable storage."""

import hashlib
import json
import os
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command
from alembic.config import Config
from app.main import create_app
from case_support import new, pdf, picture, send
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from adapters.providers.storage.local import LocalStorageProvider
from core.db.evidence_storage import reconcile
from core.db.models import DocumentVersion
from core.db.session import get_engine
from scripts.evidence import backup, fresh_database, restore, verify

pytestmark = pytest.mark.skipif(
    not os.getenv("BHOOMISETU_TEST_DATABASE_URL"), reason="Use scripts.verify_phase2a with PostgreSQL"
)


def uid():
    return str(uuid.uuid4())


def batch(c, p, files):
    data = {
        "id": uid(),
        "items": [
            {
                "id": uid(),
                "name": "record.png",
                "category": "patta",
                "size": len(b),
                "checksum": hashlib.sha256(b).hexdigest(),
            }
            for b in files
        ],
    }
    for _ in range(2):
        response = c.post(p + "/batches", json=data)
        assert response.status_code == 200, response.text
    url = p + "/batches/" + data["id"]

    def put(i):
        return send(c, url + "/items/" + data["items"][i]["id"], files[i], "record.png").json()

    return url, put


def test_partial_batch(client, config):
    config.MAX_DOCUMENTS_PER_CASE = 25
    p = new(client)
    files = [picture(color=k) for k in ("blue", "red", "green", "red")] + [b"bad"]
    url, put = batch(client, p, files)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(put, [0, 1, 2, 3, 4, 0]))
    assert client.get(url).json()["counts"] == {"COMPLETED": 3, "DUPLICATE": 1, "REJECTED": 1}
    assert len(client.get(p + "/documents").json()) == 3
    assert put(0)["status"] == "COMPLETED"
    assert batch(client, p, [files[0]])[1](0)["status"] == "DUPLICATE"
    assert client.get(new(client) + "/batches/" + url.split("/")[-1]).status_code == 404
    assert any(e["event_type"] == "batch_finished" for e in client.get(p + "/activity").json())


def test_cancel_and_retry(client, monkeypatch):
    p = new(client)
    url, put = batch(client, p, [picture(), picture(color="red")])
    with monkeypatch.context() as m:

        def error(*args, **kwargs):
            raise OSError

        m.setattr(LocalStorageProvider, "put_bytes", error)
        assert put(0)["status"] == "FAILED"
    assert client.get(p + "/batches").json()["batches"][0]["counts"]["FAILED"] == 1
    assert put(0)["status"] == "COMPLETED"
    assert client.post(url + "/cancel").status_code == 200
    assert put(1)["status"] == "CANCELLED"


def upload(c, p, raw=None):
    return send(c, p + "/documents", raw).json()


def test_library_and_archive(client, config):
    config.MAX_DOCUMENTS_PER_CASE = 1
    p = new(client)
    doc = upload(client, p)
    path = p + "/documents/" + doc["id"]

    def edit(revision, action, **kw):
        return client.patch(path, json={"revision": revision, "action": action, **kw})

    assert (
        edit(1, "edit", group_name="Block A", review_status="REVIEWED", document_type="khatian").status_code
        == 200
    )
    params = {
        "case_id": p.split("/")[-1],
        "group": "block",
        "search": "a.png",
        "review": "REVIEWED",
        "category": "khatian",
        "mime": "image/png",
        "page_size": 1,
    }
    assert client.get("/api/v1/documents", params=params).json()["total"] == 1
    assert client.get("/api/v1/documents", params={**params, "page": 2}).json()["items"] == []
    assert edit(1, "archive", reason="Testing").status_code == 409
    assert edit(2, "archive", reason="Testing").status_code == 200
    assert client.get(p + "/readiness").json()["doc_count"] == 0
    assert edit(3, "restore").status_code == 200
    assert edit(4, "archive", reason="Sample").status_code == 200
    upload(client, p, picture(color="black"))
    assert edit(5, "restore").status_code == 409


def pair(c, p):
    first = upload(c, p)
    second = send(c, p + "/documents", pdf(2), "survey.pdf", "application/pdf").json()

    def ref(d, n):
        return {"document_id": d["id"], "version_id": d["latest_version"]["id"], "page": n}

    return {
        "id": uid(),
        "title": "Fictional review",
        "description": "Compare labels on both pages",
        "category": "other_observation",
        "left": ref(first, 1),
        "right": ref(second, 2),
    }


def test_comparison(client):
    p = new(client)
    data = pair(client, p)
    left = data["left"]
    params = {"left": left["version_id"], "right": data["right"]["version_id"]}
    assert client.get(p + "/comparison", params=params).status_code == 200
    q = new(client)
    assert client.get(q + "/comparison", params=params).status_code == 404
    assert client.post(q + "/observations", json=data).status_code == 404
    left["region"] = {"x": 0.7, "y": 0, "width": 0.4, "height": 0.2}
    assert client.post(p + "/observations", json=data).status_code == 422
    left["region"]["x"] = 0.1
    left["page"] = 2
    assert client.post(p + "/observations", json=data).status_code == 422
    left["page"] = 1
    for _ in range(2):
        assert client.post(p + "/observations", json=data).status_code == 200
    path = p + "/documents/" + left["document_id"]
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(lambda k: send(client, path + "/versions", picture(color=k)), ["red", "yellow"])
        )
    assert sorted(r.json()["current_version_number"] for r in results) == [2, 3]
    obs = client.get(p + "/observations").json()
    assert len(obs) == 1 and obs[0]["left"]["version_id"] == left["version_id"]
    assert obs[0]["left"]["region"] == left["region"] and obs[0]["right"]["page"] == 2
    assert client.get(path + "/preview?version_number=1").content == picture()


def test_integrity_and_contract(client, tmp_path):
    p = new(client)
    doc = upload(client, p)
    url = p + "/documents/" + doc["id"] + "/versions/" + doc["latest_version"]["id"]
    assert not client.get(url + "/eligibility").json()["eligible"]
    assert client.post(url + "/verify").json()["integrity_status"] == "VERIFIED"
    result = client.get(url + "/eligibility").json()
    assert result["eligible"] and "document_type" not in result and "expected" not in str(result)
    f = next(tmp_path.rglob("*.png"))
    f.write_bytes(b"changed")
    assert not client.get(url + "/eligibility").json()["eligible"]
    assert client.post(url + "/verify").json()["integrity_status"] == "CHECKSUM_MISMATCH"
    assert client.get(p + "/readiness").json()["validation_failures"] == 1
    assert f.read_bytes() == b"changed"
    f.unlink()
    assert client.post(url + "/verify").json()["integrity_status"] == "MISSING"
    assert client.get(p + "/integrity").json() == {"MISSING": 1}


def test_interrupted(client, tmp_path, config):
    p = new(client)
    doc = upload(client, p)
    store = LocalStorageProvider(tmp_path)
    with Session(get_engine(config.DATABASE_URL)) as s:
        row = s.get(DocumentVersion, uuid.UUID(doc["latest_version"]["id"]))
        final = tmp_path / row.storage_key
        token = uuid.uuid4().hex
        journal = tmp_path / ".journal" / (token + ".json")
        journal.write_text(
            json.dumps({"id": token, "target": row.storage_key, "sha256": row.checksum_sha256})
        )
        final.rename(journal.with_suffix(".part"))
        unknown = tmp_path / "unknown"
        unknown.write_bytes(b"keep")
        report = reconcile(s, store, age=0)
        assert report["missing"] and report["stale"] and report["repairable"] and not final.exists()
        assert reconcile(s, store, True, age=0)["repaired"] == [row.storage_key]
        assert final.read_bytes() == picture() and unknown.read_bytes() == b"keep"
        assert not reconcile(s, store, True, age=0)["repaired"]
        final.write_bytes(b"corrupt")
        assert reconcile(s, store)["mismatch"] == [row.storage_key]


def test_backup_restore(config, tmp_path):
    with fresh_database() as url:
        cfg = Config("alembic.ini")
        db = url.render_as_string(hide_password=False)
        cfg.set_main_option("sqlalchemy.url", db.replace("%", "%%"))
        command.upgrade(cfg, "head")
        root = tmp_path / "evidence"
        config.DATABASE_URL = db
        config.LOCAL_STORAGE_PATH = str(root)
        with TestClient(create_app(config)) as c:
            p = new(c)
            data = pair(c, p)
            assert c.post(p + "/observations", json=data).status_code == 200
            assert (
                send(
                    c, p + "/documents/" + data["left"]["document_id"] + "/versions", picture(color="green")
                ).status_code
                == 201
            )
            upload(c, new(c))
            store = backup(url, root, tmp_path / "backups")
        manifest = verify(store)
        restored = restore(store, tmp_path / "restored")
        assert len(restored["versions"]) == 4 and restored["references"] == manifest["references"]
        assert len(restored["references"]) == 2 and restored["counts"]["human_observations"] == 1
        next((store / "files").rglob("*.png")).write_bytes(b"corrupt")
        with pytest.raises(ValueError):
            verify(store)

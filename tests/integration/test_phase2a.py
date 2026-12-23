"""Exercise the actual FastAPI boundary, PostgreSQL and private storage."""

import hashlib
import json
import os
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from case_support import cases, new, pdf, picture, sandbox, send, title
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from adapters.providers.storage.local import LocalStorageProvider

url = os.getenv("BHOOMISETU_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not url, reason="Use scripts.verify_phase2a with PostgreSQL")


def test_lifecycle(client):
    p = new(
        client,
        state="Tamil Nadu",
        district="Test",
        parcels=[{"parcel_reference": "A"}, {"survey_number": "B"}],
    )
    c = client.get(p + "/summary").json()
    assert c["case"]["title"] == title and len(c["parcels"]) == 2
    assert re.fullmatch("BS-[0-9]{4}-[0-9]{6}", c["case"]["case_number"])
    assert client.patch(p, json={"priority": "HIGH", "expected_version": 1}).status_code == 200
    assert client.patch(p, json={"priority": "LOW", "expected_version": 1}).status_code == 409

    def change(status, version):
        return client.post(
            p + "/transition", json={"target_status": status, "expected_version": version}
        ).status_code

    assert change("COLLECTING_DOCUMENTS", 2) == 200
    assert change("READY_FOR_ANALYSIS", 3) == 409
    assert change("PROCESSING", 3) == 409
    assert send(client, p + "/documents").status_code == 201
    assert change("READY_FOR_ANALYSIS", 4) == 200
    assert (
        client.post(p + "/archive", json={"expected_version": 5, "reason": "End of exercise"}).json()[
            "status"
        ]
        == "ARCHIVED"
    )
    assert send(client, p + "/documents").status_code == 409
    assert client.post(p + "/restore", json={"expected_version": 6}).json()["status"] == "READY_FOR_ANALYSIS"
    assert {"case_created", "priority_changed", "status_changed", "case_archived", "case_restored"} <= {
        e["event_type"] for e in client.get(p + "/activity").json()
    }


def test_parallel_writes(client):
    key = str(uuid.uuid4())
    with ThreadPoolExecutor(5) as pool:
        paths = list(pool.map(lambda _: new(client, idempotency_key=key), range(5)))
        assert len(set(paths)) == 1

        def edit(i):
            return client.patch(paths[0], json={"title": title + str(i), "expected_version": 1}).status_code

        assert sorted(pool.map(edit, range(5))) == [200, 409, 409, 409, 409]
        numbers = list(pool.map(lambda _: client.get(new(client)).json()["case_number"], range(8)))
        assert len(set(numbers)) == 8


def test_list(client):
    prefix = str(uuid.uuid4())
    for name in ["B", "A"]:
        new(client, title=prefix + name, state="Goa", priority="URGENT")
    for page, name in enumerate("AB", 1):
        data = client.get(
            cases,
            params={
                "page": page,
                "page_size": 1,
                "sort_by": "title",
                "sort_order": "asc",
                "state": "Goa",
                "status": "DRAFT",
                "priority": "URGENT",
                "search": prefix,
            },
        ).json()
        assert data["total"] == 2 and data["items"][0]["title"] == prefix + name


def test_requests(client):
    p = new(client)
    note = client.post(
        p + "/notes", json={"category": "document_request", "content": "Please attach survey"}
    ).json()
    assert client.get(p + "/readiness").json()["open_request_ids"] == [note["id"]]
    assert client.post(p + "/notes/" + note["id"] + "/resolve").json()["document_request_notes"] == 0


def test_versions(client, tmp_path):
    p = new(client) + "/documents"
    doc = send(client, p).json()
    path = p + "/" + doc["id"]
    assert doc["latest_version"]["checksum_sha256"] == hashlib.sha256(picture()).hexdigest()
    assert send(client, p).status_code == 409
    assert send(client, path + "/versions", picture("JPEG"), "b.jpg", "image/jpeg").status_code == 201
    assert len(client.get(path + "/versions").json()) == 2
    assert client.get(path + "/preview?version_number=1").content == picture()
    assert send(client, path + "/versions").status_code == 409
    other = new(client) + "/documents"
    assert send(client, other).status_code == 201
    for tail in ["", "/preview", "/versions"]:
        assert client.get(other + "/" + doc["id"] + tail).status_code == 404
    assert send(client, other + "/" + doc["id"] + "/versions").status_code == 404
    result = send(client, p, pdf(), "file.pdf", "application/pdf")
    assert result.status_code == 201
    assert client.get(p + "/" + result.json()["id"] + "/preview").headers["content-type"] == "image/png"
    assert send(client, p, picture(color="green")).status_code == 409
    next(tmp_path.rglob("*.jpg")).write_bytes(b"damaged")
    assert client.get(path + "/preview").status_code == 409


@pytest.mark.parametrize(
    "name,mime,make",
    [
        ("../a.png", "image/png", picture),
        ("a.exe", "image/png", picture),
        ("a.png", "image/jpeg", picture),
        ("a.png", "image/png", lambda: b""),
        ("a.png", "image/png", lambda: picture()[:25]),
        ("a.png", "image/png", lambda: b"x" * (5 * 1024**2 + 1)),
        ("a.pdf", "application/pdf", lambda: b"%PDF-corrupt"),
        ("a.pdf", "application/pdf", lambda: pdf(3)),
        ("a.pdf", "application/pdf", lambda: pdf(encrypted=True)),
    ],
)
def test_invalid(client, name, mime, make):
    assert send(client, new(client) + "/documents", make(), name, mime).status_code == 422


def test_storage_and_rollback(client, tmp_path, monkeypatch):
    p = new(client)
    store = LocalStorageProvider(tmp_path)
    store.put_bytes("keep", b"safe")
    with pytest.raises(FileExistsError):
        store.put_bytes("keep", b"unsafe")

    def fail(*args, **kwargs):
        raise OSError

    def fail_commit(*args):
        raise OperationalError(None, None, Exception())

    for obj, method, err in [(LocalStorageProvider, "put_bytes", fail), (Session, "commit", fail_commit)]:
        with monkeypatch.context() as patch:
            patch.setattr(obj, method, err)
            assert send(client, p + "/documents").status_code == 503
        assert client.get(p + "/documents").json() == []
        assert client.get(p).json()["version"] == 1
        assert len(client.get(p + "/activity").json()) == 1
        assert [f.read_bytes() for f in tmp_path.rglob("*") if f.is_file()] == [b"safe"]


def test_research(client, config):
    payload = {"dataset_case_id": "CASE-TN-001"}
    stats = cases + "/statistics"
    before = client.get(stats).json()
    result = client.post(sandbox, json=payload)
    assert result.status_code == 201, result.text
    p = cases + "/" + result.json()["case"]["id"]
    docs = client.get(p + "/documents").json()
    source = json.loads(Path(config.DATASET_MANIFEST_PATH).read_text("utf8"))["documents"]
    assert len(docs) == 5
    exported = json.dumps([docs, client.get(p + "/summary").json(), client.get(p + "/activity").json()])
    for d in source:
        assert hashlib.sha256(Path(d["relative_path"]).read_bytes()).hexdigest() == d["checksum_sha256"]
        if d["case_id"] == payload["dataset_case_id"]:
            assert d["document_id"] in exported and d["checksum_sha256"] in exported
            assert not d["notes"] or d["notes"] not in exported
    assert all(
        k not in exported
        for k in [
            "expected_owner",
            "candidate_discrepancies",
            "ground_truth_status",
            "expected_reasoning",
            "annotation_status",
        ]
    )
    after = client.get(stats).json()
    for k in before.keys() - {"synthetic_sandbox_investigations"}:
        assert before[k] == after[k]
    config.RESEARCH_MODE_ENABLED = False
    assert client.post(sandbox, json=payload).status_code == 403
    assert client.get(p + "/documents").status_code == 403
    assert client.get(cases + "?include_sandbox=true").status_code == 403


def test_unavailable(client, config):
    config.DATABASE_URL = None
    assert client.post(cases, json={"title": title}).status_code == 503


def test_key_reuse_and_malformed_payloads(client):
    key = str(uuid.uuid4())
    new(client, idempotency_key=key)
    assert client.post(cases, json={"title": "Different", "idempotency_key": key}).status_code == 409
    for bad in [{"title": "   "}, {"title": "bad\x00text"}, {"status": "COMPLETED"}, {"parcels": [{}]}]:
        assert client.post(cases, json={"title": title, **bad}).status_code == 422
    assert client.get(cases + "?sort_by=unknown").status_code == 422


def test_concurrent_limit(client, config):
    config.MAX_DOCUMENTS_PER_CASE = 1
    path = new(client) + "/documents"
    with ThreadPoolExecutor(2) as pool:
        statuses = list(
            pool.map(lambda color: send(client, path, picture(color=color)).status_code, ["blue", "red"])
        )
    assert sorted(statuses) == [201, 409]
    assert len(client.get(path).json()) == 1


def test_pixel_limit(client, config):
    config.MAX_IMAGE_PIXELS = 100
    assert send(client, new(client) + "/documents").status_code == 422


def test_sandbox_partial_failure(client, monkeypatch, tmp_path):
    original = LocalStorageProvider.put_bytes
    calls = 0

    def interrupted(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 3:
            raise OSError
        return original(*args, **kwargs)

    monkeypatch.setattr(LocalStorageProvider, "put_bytes", interrupted)
    before = client.get(cases + "/statistics").json()
    assert client.post(sandbox, json={"dataset_case_id": "CASE-TN-001"}).status_code == 503
    assert calls == 3 and not any(p.is_file() for p in tmp_path.rglob("*"))
    assert client.get(cases + "/statistics").json() == before

"""Function-scoped case API dependencies, independent of test collection order."""

import os

import pytest
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from core.configuration.settings import Settings
from scripts.verify_phase2a import isolated_database


@pytest.fixture
def config(tmp_path):
    # Refuse an accidental development target even before opening a test connection.
    url = os.environ["BHOOMISETU_TEST_DATABASE_URL"]
    db = make_url(url)
    assert (db.host, db.port, db.database) == ("127.0.0.1", 5433, "bhoomisetu_test")
    with isolated_database() as isolated_url:
        yield Settings(
            DATABASE_URL=isolated_url,
            LOCAL_STORAGE_PATH=str(tmp_path),
            RESEARCH_MODE_ENABLED=True,
            MAX_UPLOAD_SIZE_MB=5,
            MAX_PDF_PAGES=2,
            MAX_DOCUMENTS_PER_CASE=2,
        )


@pytest.fixture
def client(config):
    with TestClient(create_app(config)) as c:
        yield c

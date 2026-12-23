"""Run against a disposable schema in the isolated PostgreSQL test database."""

import os
import tempfile
import uuid
from contextlib import contextmanager
from unittest.mock import patch

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from sqlalchemy import create_engine
from sqlalchemy.schema import CreateSchema, DropSchema

from core.db.session import dispose_all_engines


@contextmanager
def isolated_database():
    engine = create_engine(dotenv_values(".env")["DATABASE_TEST_URL"])
    db = engine.url
    if (db.host, db.port, db.database) != ("127.0.0.1", 5433, "bhoomisetu_test"):
        raise RuntimeError("Expected local test database")
    name = "phase2a_" + uuid.uuid4().hex
    with engine.begin() as conn:
        conn.execute(CreateSchema(name))
    url = db.update_query_dict({"options": "-csearch_path=" + name}).render_as_string(hide_password=False)
    try:
        cfg = Config("alembic.ini")
        cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
        command.upgrade(cfg, "head")
        probe = create_engine(url)
        with probe.connect() as conn:
            if conn.exec_driver_sql("select current_schema()").scalar() != name:
                raise RuntimeError("Test isolation unavailable")
        probe.dispose()
        yield url
    finally:
        dispose_all_engines()
        with engine.begin() as conn:
            conn.execute(DropSchema(name, cascade=True))
        engine.dispose()


if __name__ == "__main__":
    with isolated_database() as url, tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {}):
        os.environ["BHOOMISETU_TEST_DATABASE_URL"] = url
        os.environ["BHOOMISETU_TEST_MIGRATION_URL"] = url
        raise SystemExit(
            pytest.main(["-ra", "--basetemp", folder + "/run", "-o", "cache_dir=" + folder + "/cache"])
        )

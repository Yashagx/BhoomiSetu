"""SQLAlchemy 2.x engine, connection pool, session lifecycle, and safe DB health probe."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import Literal

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

DatabaseState = Literal["connected", "disconnected", "not_configured", "migration_pending", "degraded"]

_engine_cache: dict[str, Engine] = {}
_session_cache: dict[str, sessionmaker[Session]] = {}


def build_engine(
    database_url: str,
    *,
    connect_timeout: int = 3,
    pool_size: int = 5,
    max_overflow: int = 5,
) -> Engine:
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_recycle=1800,
        connect_args={"connect_timeout": connect_timeout},
        future=True,
    )


def get_engine(database_url: str) -> Engine:
    if database_url not in _engine_cache:
        _engine_cache[database_url] = build_engine(database_url)
    return _engine_cache[database_url]


def get_session_factory(database_url: str) -> sessionmaker[Session]:
    if database_url not in _session_cache:
        _session_cache[database_url] = sessionmaker(
            bind=get_engine(database_url),
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
            class_=Session,
        )
    return _session_cache[database_url]


@contextmanager
def session_scope(database_url: str) -> Generator[Session, None, None]:
    factory = get_session_factory(database_url)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def dispose_all_engines() -> None:
    for eng in list(_engine_cache.values()):
        eng.dispose()
    _engine_cache.clear()
    _session_cache.clear()


def probe_database(
    database_url: str | None,
    expected_revision: str | None = None,
    connect_timeout: int = 3,
) -> tuple[DatabaseState, str | None, str]:
    """Return safe (status, revision, detail) without ever leaking DSN or credentials."""
    if not database_url or not database_url.strip():
        return ("not_configured", None, "DATABASE_URL is not configured.")
    try:
        eng = build_engine(database_url, connect_timeout=connect_timeout, pool_size=1, max_overflow=0)
        try:
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
                has_alembic = conn.execute(
                    text(
                        "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_name = 'alembic_version')"
                    )
                ).scalar()
                if not has_alembic:
                    return ("migration_pending", None, "Connected to PostgreSQL; Alembic schema not initialized.")
                rev = conn.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar()
                if not rev:
                    return ("migration_pending", None, "Connected to PostgreSQL; no migration revision applied.")
                if expected_revision and rev != expected_revision:
                    return ("migration_pending", str(rev), "Schema revision differs from expected head.")
                return ("connected", str(rev), "PostgreSQL connected and schema at expected revision.")
        finally:
            eng.dispose()
    except OperationalError:
        return ("disconnected", None, "PostgreSQL is unreachable at the configured local host/port.")
    except SQLAlchemyError:
        return ("degraded", None, "PostgreSQL responded with an unexpected database error.")

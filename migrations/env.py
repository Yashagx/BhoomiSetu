"""Alembic environment loading DATABASE_MIGRATION_URL / DATABASE_URL from env or settings."""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

import core.db.models  # noqa: F401  (register all 23 canonical tables)
from core.configuration.settings import Settings
from core.db.base import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_url() -> str:
    url = (
        config.get_main_option("sqlalchemy.url")
        or os.getenv("DATABASE_MIGRATION_URL")
        or os.getenv("DATABASE_URL")
    )
    if not url:
        s = Settings()
        url = s.DATABASE_MIGRATION_URL or s.DATABASE_URL
    if not url:
        raise RuntimeError(
            "No database URL configured for Alembic. Set DATABASE_MIGRATION_URL or DATABASE_URL."
        )
    return url


def run_migrations_offline() -> None:
    context.configure(
        url=_get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _get_url()
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

"""Local backups and reports. Restore only trusted, locally produced archives into a new database."""

import argparse
import json
import os
import re
import shutil
import subprocess
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from adapters.providers.storage.local import LocalStorageProvider
from core.configuration.settings import Settings
from core.db.evidence_storage import KEY, digest, reconcile
from core.db.migrations_meta import get_authoritative_alembic_head

HOME = Path(os.environ.get("BHOOMISETU_HOME", r"D:\BhoomiSetu"))
BIN = HOME / "Runtime/PostgreSQL/pgsql/bin"
BACKUPS = HOME / "Backups"
REV = get_authoritative_alembic_head()


def ensure(ok):
    if not ok:
        raise ValueError("Untrusted location, unexpected schema or inconsistent evidence inventory.")


def pg(url, tool, *args):
    ensure((url.host, url.port, url.username) == ("127.0.0.1", 5433, "bhoomisetu_owner"))
    env = dict(
        os.environ,
        PGPASSWORD=url.password,
        PGUSER=url.username,
        PGHOST=url.host,
        PGPORT="5433",
        PGDATABASE=url.database,
    )
    subprocess.run([str(BIN / (tool + ".exe")), *args], env=env, check=True, capture_output=True)


@contextmanager
def fresh_database():
    """Scoped lifetime. Never target a caller-supplied database name."""
    url = create_engine(Settings().DATABASE_MIGRATION_URL).url
    ensure(url.database == "bhoomisetu_dev" and url.port == 5433 and url.host == "127.0.0.1")
    name = "bhoomisetu_verify_" + uuid.uuid4().hex
    pw = (HOME / "Runtime/Secrets/pg_admin_pw.txt").read_text("utf-8-sig").strip()
    with psycopg.connect(
        host="127.0.0.1", port=5433, dbname="postgres", user="postgres", password=pw, autocommit=True
    ) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {} OWNER bhoomisetu_owner").format(sql.Identifier(name)))
        try:
            yield url.set(database=name)
        finally:
            conn.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def inventory(conn):
    rev = conn.exec_driver_sql("select version_num from alembic_version").scalar_one()
    ensure(rev == REV)
    data = conn.exec_driver_sql(
        """select id::text,investigation_case_id::text,document_id::text,version_number,storage_key,checksum_sha256 from document_versions order by id"""
    ).all()
    refs = conn.exec_driver_sql(
        """select e.id::text,e.investigation_case_id::text,e.document_version_id::text,p.page_number,e.source_checksum from evidence_references e left join document_pages p on e.document_page_id=p.id order by e.id"""
    ).all()
    invalid = conn.exec_driver_sql("""select count(*) from evidence_references e join document_versions v on v.id=e.document_version_id left join document_pages p on p.id=e.document_page_id
    where e.investigation_case_id<>v.investigation_case_id or e.source_checksum<>v.checksum_sha256 or p.document_version_id<>e.document_version_id or p.page_number>v.page_count""").scalar_one()
    ensure(not invalid)
    counts = {
        t: conn.exec_driver_sql("select count(*) from " + t).scalar_one()
        for t in ("documents", "investigation_cases", "human_observations", "audit_events", "upload_batches")
    }
    return {
        "migration": rev,
        "counts": counts,
        "versions": [list(r) for r in data],
        "references": [list(r) for r in refs],
    }


def copy_versions(rows, source, destination=None):
    for _, case, doc, num, key, sha in rows:
        ensure(KEY.fullmatch(key) and key.split("/")[1:5] == [case, "docs", doc, "v" + str(num)])
        src = source / key
        ensure(src.resolve() == src and digest(src) == sha)
        if destination:
            target = destination / key
            target.parent.mkdir(parents=True, exist_ok=True)
            ensure(target.resolve() == target)
            with src.open("rb") as inp, target.open("xb") as out:
                shutil.copyfileobj(inp, out)
            ensure(digest(target) == sha)


def backup(url, source, root=BACKUPS):
    ensure(url.database == "bhoomisetu_dev" or re.fullmatch("bhoomisetu_verify_[a-f0-9]{32}", url.database))
    stamp = datetime.now(UTC)
    directory = root / (stamp.strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex)
    directory.mkdir(parents=True)
    dump = directory / "database.dump"
    engine = create_engine(url, isolation_level="REPEATABLE READ")
    with engine.begin() as c:
        c.execute(text("SET TRANSACTION READ ONLY"))
        snap = c.execute(text("select pg_export_snapshot()")).scalar_one()
        contents = inventory(c)
        pg(
            url,
            "pg_dump",
            "--format=custom",
            "--no-owner",
            "--no-acl",
            "--schema=public",
            "--snapshot=" + snap,
            "-f",
            str(dump),
        )
        copy_versions(contents["versions"], source, directory / "files")
    engine.dispose()
    contents.update(schema="phase2b/1", created=stamp.isoformat(), dump_sha256=digest(dump))
    manifest = directory / "manifest.json"
    manifest.write_text(json.dumps(contents, indent=2), "utf8")
    (directory / "manifest.sha256").write_text(digest(manifest), "ascii")
    return directory


def verify(directory):
    manifest = directory / "manifest.json"
    for f in [manifest, directory / "manifest.sha256", directory / "database.dump"]:
        ensure(f.resolve() == f)
    ensure(digest(manifest) == (directory / "manifest.sha256").read_text("ascii"))
    data = json.loads(manifest.read_text("utf8"))
    ensure(
        data["schema"] == "phase2b/1"
        and data["migration"] == REV
        and data["dump_sha256"] == digest(directory / "database.dump")
    )
    copy_versions(data["versions"], directory / "files")
    return data


def restore(directory, destination):
    data = verify(directory)
    with fresh_database() as url:
        pg(
            url,
            "pg_restore",
            "--no-owner",
            "--no-acl",
            "--exit-on-error",
            "--schema=public",
            "--single-transaction",
            "--dbname",
            url.database,
            str(directory / "database.dump"),
        )
        destination.mkdir(parents=True, exist_ok=False)
        copy_versions(data["versions"], directory / "files", destination)
        engine = create_engine(url)
        with engine.connect() as c:
            restored = inventory(c)
            ensure(all(data[k] == v for k, v in restored.items()))
            copy_versions(restored["versions"], destination)
        engine.dispose()
        return restored


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["backup", "verify", "restore", "reconcile"])
    parser.add_argument("--backup")
    parser.add_argument("--repair", action="store_true")
    args = parser.parse_args()
    cfg = Settings()
    root = cfg.resolved_storage_path()
    ensure(root == HOME / "documents" and root.resolve() == root)
    engine = create_engine(cfg.DATABASE_MIGRATION_URL)
    ensure((engine.url.host, engine.url.port, engine.url.database) == ("127.0.0.1", 5433, "bhoomisetu_dev"))
    if args.action == "reconcile":
        with Session(engine) as s:
            print(json.dumps(reconcile(s, LocalStorageProvider(root), args.repair), indent=2))
    elif args.action == "backup":
        print("Backup ID", backup(engine.url, root).name)
    else:
        ensure(args.backup and re.fullmatch("[0-9]{8}T[0-9]{6}Z_[a-f0-9]{32}", args.backup))
        directory = BACKUPS / args.backup
        if args.action == "restore":
            out = HOME / "restored-evidence" / uuid.uuid4().hex
            result = restore(directory, out)
            print("Disposable database verified. Restored file set", out.name)
        else:
            result = verify(directory)
        print(
            "Verified", len(result["versions"]), "versions", len(result["references"]), "evidence references"
        )


if __name__ == "__main__":
    main()

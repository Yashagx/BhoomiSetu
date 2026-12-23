"""Local recovery operations. Only repair a journal + committed version + digest match."""

import hashlib
import json
import logging
import os
import re
import time
import uuid
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from core.db.models.investigation import DocumentVersion

LOCK = 762818120
KEY = re.compile(
    r"(?:cases|sandbox)/[a-f0-9-]{36}/docs/[a-f0-9-]{36}/v[1-9][0-9]*/[0-9a-f]{32}\.(?:png|jpeg|jpg|pdf)"
)


def digest(path: Path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inspect_file(path, expected):
    try:
        return "VERIFIED" if digest(path) == expected else "CHECKSUM_MISMATCH"
    except FileNotFoundError:
        return "MISSING"
    except OSError:
        return "UNREADABLE"


def publish(stage, final):
    final.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive atomic publication on the same NTFS volume. Never replace a name.
    os.link(stage, final)
    stage.unlink()


def store_evidence(session, storage, key, data, mime):
    assert KEY.fullmatch(key)
    op = uuid.uuid4().hex
    meta = storage._safe_path(".journal/" + op + ".json")
    part = ".journal/" + op + ".part"
    stage = storage._safe_path(part)
    final = storage._safe_path(key)
    meta.parent.mkdir(exist_ok=True)
    sha = hashlib.sha256(data).hexdigest()
    with meta.open("x", encoding="utf8") as out:
        json.dump({"id": op, "target": key, "sha256": sha, "started": time.time()}, out)
        out.flush()
        os.fsync(out.fileno())
    try:
        storage.put_bytes(part, data, content_type=mime)
        if digest(stage) != sha:
            raise OSError("Staged checksum mismatch")
        publish(stage, final)
    except Exception:
        if not stage.exists() and not final.exists():
            meta.unlink(missing_ok=True)
        raise
    session.info["stored_keys"].append((key, meta, sha))


def settle(entries, storage, url, success):
    """Leave a journal for a later inspection on uncertain commit or cleanup."""
    from core.db.session import get_engine

    for key, meta, sha in entries:
        try:
            if not success:
                with get_engine(url).connect() as conn:
                    conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": LOCK})
                    if conn.scalar(select(DocumentVersion.id).where(DocumentVersion.storage_key == key)):
                        continue
                    if inspect_file(storage._safe_path(key), sha) != "VERIFIED":
                        continue
                    storage.delete(key)
            meta.unlink(missing_ok=True)
        except (OSError, SQLAlchemyError):
            logging.getLogger(__name__).warning("Pending storage operation requires reconciliation.")


def reconcile(session, storage, repair=False, age=600):
    session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": LOCK})
    root = storage.root_dir
    report = {
        k: []
        for k in (
            "missing",
            "unreferenced",
            "stale",
            "incomplete",
            "mismatch",
            "repairable",
            "repaired",
            "inspect",
        )
    }
    refs = dict(session.execute(select(DocumentVersion.storage_key, DocumentVersion.checksum_sha256)).all())
    safe = {}
    for key, sha in refs.items():
        if not KEY.fullmatch(key):
            report["inspect"].append("invalid stored identifier")
            continue
        path = storage._safe_path(key)
        safe[key] = path
        state = inspect_file(path, sha)
        if state != "VERIFIED":
            report[{"MISSING": "missing", "CHECKSUM_MISMATCH": "mismatch"}.get(state, "inspect")].append(key)
    for folder, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if (Path(folder) / d).resolve() == Path(folder) / d]
        for name in names:
            f = Path(folder) / name
            key = f.relative_to(root).as_posix()
            if f.resolve() != f:
                report["inspect"].append(key)
                continue
            if not key.startswith(".journal/"):
                if key not in refs:
                    report["unreferenced"].append(key)
                    report["inspect"].append(key)
                continue
            if not f.exists():
                continue
            stale = time.time() - f.stat().st_mtime >= age
            if f.suffix == ".part":
                if stale:
                    report["stale"].append(key)
                continue
            report["incomplete"].append(key)
            try:
                if not stale:
                    continue
                if not re.fullmatch("[a-f0-9]{32}.json", name) or f.stat().st_size > 4096:
                    raise ValueError
                journal = json.loads(f.read_text("utf8"))
                target = journal["target"]
                part = f.with_suffix(".part")
                if (
                    journal["id"] != f.stem
                    or target not in safe
                    or journal["sha256"] != refs[target]
                    or part.resolve() != part
                ):
                    raise ValueError
                final = safe[target]
                match = inspect_file(final, refs[target]) == "VERIFIED"
                if part.exists() and inspect_file(part, refs[target]) != "VERIFIED":
                    raise ValueError
                if not match and (final.exists() or not part.is_file()):
                    raise ValueError
                report["repairable"].append(target)
                if repair:
                    if not match:
                        publish(part, final)
                    if inspect_file(final, refs[target]) != "VERIFIED":
                        raise ValueError
                    part.unlink(missing_ok=True)
                    f.unlink()
                    report["repaired"].append(target)
            except (OSError, KeyError, ValueError, TypeError):
                report["inspect"].append(key)
    return report

"""Path-traversal-safe local filesystem storage adapter."""

from __future__ import annotations

import hashlib
import mimetypes
import os
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from adapters.providers.storage.base import StorageProvider, StorageSecurityError
from core.contracts.providers import StoredObjectMetadata


class LocalStorageProvider(StorageProvider):
    provider_id = "local"

    def __init__(self, root_dir: Path | str) -> None:
        self.root_dir = Path(root_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, object_key: str) -> Path:
        if not object_key or "\x00" in object_key:
            raise StorageSecurityError("Invalid object key.")
        if "\\" in object_key or object_key.startswith("/") or ":" in object_key:
            raise StorageSecurityError("Object key must be a relative POSIX path without drive specifiers.")
        posix = PurePosixPath(object_key)
        if posix.is_absolute() or any(part in ("..", ".", "") for part in posix.parts):
            raise StorageSecurityError("Path traversal or invalid segment rejected.")
        candidate = (self.root_dir / Path(*posix.parts)).resolve()
        try:
            candidate.relative_to(self.root_dir)
        except ValueError as exc:
            raise StorageSecurityError("Resolved path escapes configured storage root.") from exc
        return candidate

    def put_bytes(self, object_key: str, data: bytes, content_type: str | None = None) -> StoredObjectMetadata:
        target = self._safe_path(object_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        stream = target.open("xb")
        try:
            with stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        except OSError:
            target.unlink(missing_ok=True)
            raise
        digest = hashlib.sha256(data).hexdigest()
        guessed = content_type or mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        return StoredObjectMetadata(
            provider_id=self.provider_id,
            object_key=object_key,
            size_bytes=len(data),
            sha256=digest,
            content_type=guessed,
            created_at=datetime.now(UTC),
        )

    def get_bytes(self, object_key: str) -> bytes:
        target = self._safe_path(object_key)
        if not target.is_file():
            raise FileNotFoundError(f"Object not found: {object_key}")
        return target.read_bytes()

    def exists(self, object_key: str) -> bool:
        return self._safe_path(object_key).is_file()

    def get_metadata(self, object_key: str) -> StoredObjectMetadata:
        target = self._safe_path(object_key)
        if not target.is_file():
            raise FileNotFoundError(f"Object not found: {object_key}")
        data = target.read_bytes()
        stat = target.stat()
        guessed = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        return StoredObjectMetadata(
            provider_id=self.provider_id,
            object_key=object_key,
            size_bytes=stat.st_size,
            sha256=hashlib.sha256(data).hexdigest(),
            content_type=guessed,
            created_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC),
        )

    def delete(self, object_key: str) -> bool:
        target = self._safe_path(object_key)
        if target.is_file():
            target.unlink()
            return True
        return False

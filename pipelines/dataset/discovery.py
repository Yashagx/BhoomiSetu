"""Portable filesystem discovery handling heterogeneous state subfolder depths."""

from __future__ import annotations

import hashlib
from pathlib import Path

from pydantic import BaseModel

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".pdf", ".tif", ".tiff"}


class DiscoveredAsset(BaseModel):
    relative_path: str
    filename: str
    extension: str
    state_folder: str
    depth: int
    size_bytes: int
    sha256: str


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def discover_dataset_files(repo_root: Path, dataset_subdir: str = "BS/DATASET") -> list[DiscoveredAsset]:
    """Recursively discover dataset files regardless of subfolder depth (e.g. TN/1/ vs WB/)."""
    base = (repo_root / dataset_subdir).resolve()
    if not base.is_dir():
        return []
    assets: list[DiscoveredAsset] = []
    for path in sorted(base.rglob("*")):
        if not path.is_file():
            continue
        ext = path.suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            continue
        rel_repo = path.relative_to(repo_root.resolve()).as_posix()
        rel_base = path.relative_to(base)
        state_folder = rel_base.parts[0] if len(rel_base.parts) > 0 else "unknown"
        assets.append(
            DiscoveredAsset(
                relative_path=rel_repo,
                filename=path.name,
                extension=ext,
                state_folder=state_folder,
                depth=len(rel_base.parts),
                size_bytes=path.stat().st_size,
                sha256=compute_sha256(path),
            )
        )
    return assets

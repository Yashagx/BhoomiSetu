"""Reproducibility metadata capture (never records secrets or credentials)."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def get_git_revision() -> tuple[str, bool]:
    try:
        rev = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True, stderr=subprocess.DEVNULL, timeout=5
        ).strip()
        dirty_out = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=REPO_ROOT, text=True, stderr=subprocess.DEVNULL, timeout=5
        ).strip()
        return rev, bool(dirty_out)
    except (OSError, subprocess.SubprocessError):
        return "unknown", False


def compute_model_checksum(model_path: Path | None) -> str | None:
    if model_path is None or not model_path.is_file():
        return None
    h = hashlib.sha256()
    with model_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def capture_reproducibility_metadata(
    *,
    doc_texts: dict[str, str],
    model_path: Path | None = None,
    include_model_hash: bool = False,
) -> dict[str, Any]:
    rev, dirty = get_git_revision()
    ocr_fp = sha256_text("|".join(f"{k}:{sha256_text(v)}" for k, v in sorted(doc_texts.items())))
    return {
        "source_revision": rev,
        "working_tree_dirty": dirty,
        "ocr_input_fingerprint": ocr_fp,
        "model_checksum": compute_model_checksum(model_path) if include_model_hash else None,
        "document_count": len(doc_texts),
    }

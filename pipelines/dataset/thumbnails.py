"""Cached thumbnail generator (writes ONLY to datasets/thumbnails/, never modifies originals)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image


def ensure_thumbnail(
    source_path: Path,
    thumb_dir: Path,
    document_id: str,
    checksum_sha256: str,
    max_width: int = 380,
) -> Path:
    """Create or reuse a cached WEBP/PNG thumbnail keyed by document_id + short SHA-256."""
    thumb_dir.mkdir(parents=True, exist_ok=True)
    safe_id = "".join(c for c in document_id if c.isalnum() or c in ("-", "_"))
    out_path = thumb_dir / f"{safe_id}_{checksum_sha256[:10]}.webp"
    if out_path.is_file():
        return out_path
    with Image.open(source_path) as img:
        rgb = img.convert("RGB")
        w, h = rgb.size
        if w > max_width:
            ratio = max_width / float(w)
            rgb = rgb.resize((max_width, max(1, int(h * ratio))), Image.Resampling.LANCZOS)
        tmp = out_path.with_suffix(".webp.tmp")
        rgb.save(tmp, format="WEBP", quality=82, method=4)
        tmp.replace(out_path)
    return out_path

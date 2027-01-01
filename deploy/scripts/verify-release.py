"""Automated release completeness checker: fails before deployment if any required module or asset is missing."""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

REQUIRED_PREFIXES = (
    "apps/api/app/main.py",
    "apps/web/dist/index.html",
    "agents/",
    "core/",
    "adapters/",
    "pipelines/",
    "rules/",
    "knowledge/",
    "eval/",
    "migrations/",
    "alembic.ini",
    "pyproject.toml",
)
FORBIDDEN_SUFFIXES = (".env", ".pem", ".key", ".gguf")


def verify_release_zip(zip_path: Path) -> int:
    if not zip_path.is_file():
        print(f"FAIL: Release archive not found: {zip_path}")
        return 1
    with zipfile.ZipFile(zip_path) as z:
        names = [n.replace("\\", "/") for n in z.namelist()]
        missing = [req for req in REQUIRED_PREFIXES if not any(n == req or n.startswith(req) for n in names)]
        unsafe = [n for n in names if n.startswith("/") or ".." in n.split("/")]
        leaked = [
            n for n in names
            if (n.endswith(FORBIDDEN_SUFFIXES) or "/.env" in n)
            and not n.endswith(".example")
        ]
    if missing:
        print("FAIL: Missing required entries:", missing)
        return 2
    if unsafe:
        print("FAIL: Unsafe paths detected:", unsafe)
        return 3
    if leaked:
        print("FAIL: Forbidden sensitive files detected:", leaked)
        return 4
    print(f"PASS: {zip_path.name} ({len(names)} entries, all required packages present, 0 leaks, 0 unsafe paths)")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python deploy/scripts/verify-release.py <release.zip>")
        raise SystemExit(1)
    raise SystemExit(verify_release_zip(Path(sys.argv[1])))

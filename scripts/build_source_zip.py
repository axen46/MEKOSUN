#!/usr/bin/env python3
"""Package clean, secret-free MEKOSUN source repository into submission/MEKOSUN_Source_Code.zip."""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_ZIP = ROOT / "submission" / "MEKOSUN_Source_Code.zip"

EXCLUDE_DIRS = {
    ".certs",
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "previews",
    "recordings",
    "video_work_v36",
    "video_frame_checks",
}

EXCLUDE_FILES = {
    ".env",
    ".DS_Store",
    "analyst_adjudications.json",
}

EXCLUDE_EXTS = {".pyc", ".pyo", ".pyd", ".mp4", ".mov", ".zip", ".pptx", ".pdf"}


def should_include(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    parts = rel.parts
    for part in parts[:-1]:
        if part in EXCLUDE_DIRS:
            return False
    name = path.name
    if name in EXCLUDE_FILES:
        return False
    if path.suffix.lower() in EXCLUDE_EXTS:
        return False
    if parts[0] == "submission" and name != "SUBMISSION_FORM_PACK.md":
        return False
    return True


def main() -> None:
    OUT_ZIP.parent.mkdir(parents=True, exist_ok=True)
    added = 0
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for dirpath, dirnames, filenames in os.walk(ROOT):
            cur = Path(dirpath)
            dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDE_DIRS)
            for fname in sorted(filenames):
                fpath = cur / fname
                if not should_include(fpath):
                    continue
                arc = f"MEKOSUN/{fpath.relative_to(ROOT).as_posix()}"
                zf.write(fpath, arcname=arc)
                added += 1

        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"Corrupted zip entry: {bad}")
        for name in zf.namelist():
            if name.endswith("/.env") or name == "MEKOSUN/.env":
                raise RuntimeError(f"SECURITY GUARD: secret file {name} leaked into zip!")

    print(f"Created {OUT_ZIP.relative_to(ROOT)} ({OUT_ZIP.stat().st_size:,} bytes, {added} files, clean)")


if __name__ == "__main__":
    main()

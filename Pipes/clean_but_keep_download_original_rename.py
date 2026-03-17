#!/usr/bin/env python3
"""
Clean generated assets but keep already-downloaded inserts and rename them
back to their original filenames.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSERT_DIR = ROOT / "swisser" / "Universal_pipe" / "Insert"
RENAMER_SCRIPT = ROOT / "precise_placer" / "program" / "original_renamer.py"
PRESERVED_SUFFIXES = {
    ".mov",
    ".mp4",
    ".mxf",
    ".m4v",
    ".mpg",
    ".mpeg",
    ".webm",
    ".wav",
    ".aif",
    ".aiff",
    ".mp3",
}
TARGETS = [
    ROOT / "Insert_downloader" / "output",
    ROOT / "Insert_editor" / "output",
    ROOT / "Comparser" / "output",
    ROOT / "premiere_automator" / "output" / "csv",
    ROOT / "premiere_automator" / "output" / "xml",
]


def wipe_directory(path: Path) -> None:
    """Delete everything in the provided directory."""
    if not path.exists():
        return
    for item in list(path.iterdir()):
        if item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
        else:
            try:
                item.unlink()
            except OSError:
                pass


def clean_insert_dir(path: Path) -> None:
    """
    Remove everything from the insert directory except already-downloaded video/audio files.
    """
    if not path.exists():
        return

    for item in list(path.iterdir()):
        if item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
            continue
        if item.name.startswith("."):
            item.unlink(missing_ok=True)
            continue
        if item.suffix.lower() not in PRESERVED_SUFFIXES:
            item.unlink(missing_ok=True)


def run_original_renamer(insert_dir: Path, renamer_script: Path) -> None:
    """Invoke the original renamer so kept files keep their canonical names."""
    if not renamer_script.exists():
        raise FileNotFoundError(f"Renamer script missing: {renamer_script}")
    insert_dir = insert_dir.expanduser().resolve()
    subprocess.run(
        [sys.executable, str(renamer_script), "--insert-dir", str(insert_dir)],
        check=True,
    )


def main() -> None:
    for target in TARGETS:
        wipe_directory(target.expanduser())

    clean_insert_dir(INSERT_DIR.expanduser())
    run_original_renamer(INSERT_DIR, RENAMER_SCRIPT)


if __name__ == "__main__":
    main()

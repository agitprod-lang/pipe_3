#!/usr/bin/env python3
"""
Remove generated assets from key pipeline directories.
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = [
    ROOT / "swisser" / "Universal_pipe" / "Insert",
    ROOT / "Insert_downloader" / "output",
    ROOT / "Insert_editor" / "output",
    ROOT / "insert_creator" / "output",
    ROOT / "Comparser" / "output",
    ROOT / "premiere_automator" / "output" / "csv",
    ROOT / "premiere_automator" / "output" / "xml",
]


def wipe_directory(path: Path) -> None:
    if not path.exists():
        return
    for entry in list(path.iterdir()):
        if entry.is_dir():
            shutil.rmtree(entry, ignore_errors=True)
        else:
            try:
                entry.unlink()
            except OSError:
                pass


def main() -> None:
    for target in TARGETS:
        wipe_directory(target.expanduser())


if __name__ == "__main__":
    main()

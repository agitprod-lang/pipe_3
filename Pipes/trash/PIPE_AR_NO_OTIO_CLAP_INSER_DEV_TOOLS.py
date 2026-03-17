#!/usr/bin/env python3
"""Sequentially runs the Swisser dev tools pipeline for AR NO-OTIO Clap."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, List, Optional


def _read_wait_seconds(default: int = 120) -> int:
    """Allow overriding the wait duration through SWISSER_TRANSCRIPTION_WAIT_SECONDS."""
    raw_value = os.environ.get("SWISSER_TRANSCRIPTION_WAIT_SECONDS")
    if not raw_value:
        return default
    try:
        return max(0, int(raw_value))
    except ValueError:
        print(
            "Invalid SWISSER_TRANSCRIPTION_WAIT_SECONDS value "
            f"{raw_value!r}. Falling back to {default} seconds."
        )
        return default


def _truthy(value: Optional[str]) -> bool:
    if value is None:
        return False
    return value.strip().lower() not in {"0", "false", "no", "off", ""}


def resolve_script_path(path_hint: str) -> Optional[Path]:
    """Resolve the most likely location of a script based on the provided hint."""
    hint = path_hint.strip()
    candidates: List[Path] = []
    initial = Path(hint).expanduser()
    candidates.append(initial)

    if hint.startswith("/Desktop"):
        candidates.append(Path.home() / hint.lstrip("/"))

    if not initial.suffix:
        candidates.append(initial.with_suffix(".py"))
        if hint.startswith("/Desktop"):
            candidates.append((Path.home() / hint.lstrip("/")).with_suffix(".py"))

    seen: set[str] = set()
    for candidate in candidates:
        candidate = candidate.expanduser()
        key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        if candidate.exists():
            return candidate
    return None


def resolve_existing_path(path_hint: str) -> Optional[Path]:
    hint = Path(path_hint).expanduser()
    candidates = [hint]
    if path_hint.startswith("/Desktop"):
        candidates.append(Path.home() / path_hint.lstrip("/"))
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def run_python_script(step_name: str, path_hint: str) -> None:
    script_path = resolve_script_path(path_hint)
    if not script_path:
        raise FileNotFoundError(f"Could not locate script for {step_name}: {path_hint}")

    print(f"\n==> {step_name}")
    print(f"    Running {script_path}")
    subprocess.run([sys.executable, str(script_path)], check=True)


def wait_with_updates(step_name: str, total_seconds: int, tick: int = 30) -> None:
    print(f"\n==> {step_name}")
    remaining = total_seconds
    while remaining > 0:
        sleep_time = min(tick, remaining)
        time.sleep(sleep_time)
        remaining -= sleep_time
        print(f"    ...{remaining} seconds remaining")


def run_first_available(step_name: str, path_hints: Iterable[str]) -> None:
    for hint in path_hints:
        try:
            run_python_script(step_name, hint)
            return
        except FileNotFoundError:
            continue
    raise FileNotFoundError(f"No valid script found for {step_name}")


def _file_modified_today(file_path: Path) -> bool:
    try:
        modified = datetime.fromtimestamp(file_path.stat().st_mtime)
    except OSError:
        return False
    return modified.date() == date.today()


def html_exists_for_today(output_hint: str) -> bool:
    directory = resolve_existing_path(output_hint)
    if not directory or not directory.is_dir():
        return False
    for file_path in directory.glob("*.html"):
        if _file_modified_today(file_path):
            return True
    return False


def build_pipeline(wait_seconds: int) -> List[dict]:
    return [
        {
            "kind": "script",
            "name": "Fetch Swisser HTML",
            "path": "/Desktop/code/code_video/swisser/get_html/main.py",
            "skip_if_today_html_exists": "/Desktop/code/code_video/swisser/get_html/output",
        },
        {
            "kind": "script",
            "name": "Create Clap XML",
            "path": "/Desktop/code/code_video/clap_editor/program/program_12.py",
        },
        {
            "kind": "script",
            "name": "Import XML in Premiere",
            "path": "/Desktop/code/code_video/clap_editor/program/import_xml_in_premiere.py",
        },
        {
            "kind": "wait",
            "name": "Transcription pause",
            "seconds": wait_seconds,
        },
        {
            "kind": "script",
            "name": "Export CSV from Premiere",
            "path": "/Desktop/code/code_video/clap_editor/program/csv_exporter.py",
        },
        {
            "kind": "script",
            "name": "Compare files with reference",
            "path": "/Desktop/code/code_video/Comparser/program/post_clap_comparser.py",
        },
        {
            "kind": "script",
            "name": "Round shadow image inserts",
            "path": "/Desktop/code/code_video/Insert_editor/program/round_shadow_images_in_swisser.py",
        },
        {
            "kind": "script",
            "name": "Precise placer",
            "path": "/Users/mathieusandana/Desktop/code/code_video/precise_placer/program/precise_renamer_with_extract.py",
        },
        {
            "kind": "script_options",
            "name": "Precise placer in Adobe",
            "paths": [
                "/Desktop/code/code_video/precise_placer/program/precise_placer_in_adobe.py",
                "/Users/mathieusandana/Desktop/code/code_video/precise_placer/program/precise_placer_in_adobe.py",
                "/Desktop/code/code_video/precise_placer/program/precise_placer_in_adobe",
            ],
        },
        {
            "kind": "script",
            "name": "Unified uploader",
            "path": "/Users/mathieusandana/Desktop/code/code_video/uploader/program/unified_uploader.py",
        },
    ]


def should_skip_fetch_html(output_hint: str) -> bool:
    if _truthy(os.environ.get("SWISSER_FORCE_FETCH_HTML")):
        return False
    return html_exists_for_today(output_hint)


def main() -> None:
    wait_seconds = _read_wait_seconds()
    steps = build_pipeline(wait_seconds)

    for index, step in enumerate(steps, start=1):
        try:
            if step["kind"] == "script":
                skip_dir = step.get("skip_if_today_html_exists")
                if skip_dir and should_skip_fetch_html(skip_dir):
                    print(f"\n==> {step['name']}")
                    print("    Skipping (HTML for today already exists).")
                    continue
                run_python_script(step["name"], step["path"])
            elif step["kind"] == "wait":
                wait_with_updates(step["name"], step["seconds"])
            elif step["kind"] == "script_options":
                run_first_available(step["name"], step["paths"])
            else:
                raise ValueError(f"Unknown step kind: {step['kind']}")
        except Exception as exc:  # noqa: BLE001
            print(f"\nPipeline stopped at step {index}: {step['name']}\n{exc}")
            sys.exit(1)

    print("\nPipeline completed successfully.")


if __name__ == "__main__":
    main()

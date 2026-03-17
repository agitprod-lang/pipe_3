#!/usr/bin/env python3
"""Pipeline runner for the AR NO-OTIO workflow that outputs XML for Premiere."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, Sequence


PYTHON_BIN = os.environ.get("PIPE_PYTHON_BIN", "python3.11")


HTML_OUTPUT_DIR = Path("~/Desktop/code/code_video/swisser/get_html/output")
GET_HTML_SCRIPT = Path("~/Desktop/code/code_video/swisser/get_html/main.py")

CLAP_XML_GENERATOR_SCRIPT = Path("~/Desktop/code/code_video/clap_editor/program/program_12.py")
CLAP_XML_OUTPUT_DIR = Path("~/Desktop/code/code_video/clap_editor/output")

IMPORT_XML_SCRIPT = Path("~/Desktop/code/code_video/clap_editor/program/import_xml_in_premiere.py")
CSV_EXPORT_SCRIPT = Path("~/Desktop/code/code_video/clap_editor/program/csv_exporter.py")

POST_CLAP_COMPARER_SCRIPT = Path(
    "~/Desktop/code/code_video/Comparser/program/post_clap_comparser_with_comment_subscribe_tippee_intro_Zoom.py"
)
ROUND_SHADOW_SCRIPT = Path("~/Desktop/code/code_video/Insert_editor/program/round_shadow_images_keep_size.py")
ANIMATOR_SCRIPT = Path("~/Desktop/code/code_video/Insert_editor/program/animator_posittioner_scaler_for_swisser.py")

PRECISE_RENAMER_SCRIPT = Path(
    "~/Desktop/code/code_video/precise_placer/program/independant_precise_renamer_with_extract.py"
)
XML_INSERTOR_SCRIPT = Path("~/Desktop/code/code_video/xml_insertor/program/program6.py")
SECOND_IMPORT_SCRIPT = Path("~/Desktop/code/code_video/xml_insertor/program/second_import_xml_in_premiere.py")
XML_INSERTOR_OUTPUT_DIR = Path("~/Desktop/code/code_video/xml_insertor/output")
SWISSER_INSERT_DIR = Path("~/Desktop/code/code_video/swisser/download/insert")
DISPERSION_REFERENCE_DIR = Path("~/Downloads/dispersion")
CLAP_EDITOR_OUTPUT_DIR = Path("~/Desktop/code/code_video/clap_editor/output")
CLAP_CSV_MAX_AGE_HOURS = 10
RAW_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}
FETCH_HTML_WEEKDAYS = {0, 1, 2}  # Mon-Wed


def _read_wait_seconds(default: int = 5) -> int:
    """Allow overriding wait length via SWISSER_TRANSCRIPTION_WAIT_SECONDS."""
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


def resolve_path(path: Path) -> Path:
    resolved = path.expanduser()
    if not resolved.exists():
        raise FileNotFoundError(f"Missing path: {resolved}")
    return resolved


def run_python_script(step_name: str, script: Path, extra_args: Sequence[str] | None = None) -> None:
    script_path = resolve_path(script)
    args: list[str] = [PYTHON_BIN, str(script_path)]
    if extra_args:
        args.extend(extra_args)

    print(f"\n==> {step_name}")
    print("    Running:", " ".join(args))
    subprocess.run(args, check=True)


def wait_with_updates(step_name: str, total_seconds: int, tick: int = 30) -> None:
    print(f"\n==> {step_name}")
    remaining = total_seconds
    while remaining > 0:
        sleep = min(remaining, tick)
        time.sleep(sleep)
        remaining -= sleep
        print(f"    ...{remaining} seconds remaining")


def _file_modified_today(path: Path) -> bool:
    try:
        modified = datetime.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return False
    return modified.date() == date.today()


def any_today_files(directory_hint: Path, pattern: str) -> bool:
    directory = resolve_path(directory_hint)
    if not directory.is_dir():
        return False
    for file_path in directory.glob(pattern):
        if _file_modified_today(file_path):
            return True
    return False


def should_fetch_html() -> bool:
    if os.environ.get("SWISSER_FORCE_FETCH_HTML"):
        return True
    if os.environ.get("SWISSER_SKIP_HTML"):
        return False
    if html_exports_available():
        return False
    weekday = date.today().weekday()
    if weekday in FETCH_HTML_WEEKDAYS:
        return True
    # Outside Mon-Wed we still fall back to fetching so the pipeline can proceed.
    return True


def html_exports_available() -> bool:
    try:
        directory = resolve_path(HTML_OUTPUT_DIR)
    except FileNotFoundError:
        return False
    if not directory.is_dir():
        return False
    # Reuse the most recent HTML if the directory already contains exports.
    return any(directory.glob("*.html"))


def latest_file(directory_hint: Path, patterns: Iterable[str]) -> Path:
    directory = resolve_path(directory_hint)
    if not directory.is_dir():
        raise FileNotFoundError(f"Not a directory: {directory}")

    candidates: list[tuple[float, Path]] = []
    for pattern in patterns:
        for file_path in directory.glob(pattern):
            try:
                candidates.append((file_path.stat().st_mtime, file_path))
            except OSError:
                continue
    if not candidates:
        raise FileNotFoundError(f"No files matching {list(patterns)} in {directory}")
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def ensure_recent_clap_csv(max_age_hours: int = CLAP_CSV_MAX_AGE_HOURS) -> Path:
    """Abort if clap_editor output lacks a sufficiently recent CSV."""
    directory = resolve_path(CLAP_EDITOR_OUTPUT_DIR)
    if not directory.is_dir():
        raise SystemExit(f"error: clap_editor output directory missing: {directory}")
    if max_age_hours <= 0:
        max_age_hours = CLAP_CSV_MAX_AGE_HOURS
    cutoff = time.time() - max_age_hours * 3600
    candidates: list[tuple[float, Path]] = []
    for file_path in directory.glob("*.csv"):
        try:
            mtime = file_path.stat().st_mtime
        except OSError:
            continue
        candidates.append((mtime, file_path))
    if not candidates:
        raise SystemExit(
            f"error: no CSV files found in {directory}; run clap_editor export before continuing."
        )
    candidates.sort(key=lambda item: item[0], reverse=True)
    latest_mtime, latest_path = candidates[0]
    if latest_mtime < cutoff:
        age_hours = (time.time() - latest_mtime) / 3600
        raise SystemExit(
            "error: the newest CSV in "
            f"{directory} is {age_hours:.1f}h old; post_clap_comparser.py requires a file "
            f"generated within the last {max_age_hours} hours."
        )
    return latest_path


def _collect_raw_image_names(root: Path) -> set[str]:
    names: set[str] = set()
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in RAW_IMAGE_EXTENSIONS:
            continue
        try:
            relative = str(path.relative_to(root))
        except ValueError:
            relative = path.name
        names.add(relative)
    return names


def insert_image_processors_needed() -> tuple[bool, str | None]:
    swisser_dir = resolve_path(SWISSER_INSERT_DIR)
    swisser_images = _collect_raw_image_names(swisser_dir)
    if not swisser_images:
        reason = f"No raw image inserts detected in {swisser_dir}"
        try:
            reference_dir = resolve_path(DISPERSION_REFERENCE_DIR)
        except FileNotFoundError:
            reference_dir = None
        if reference_dir:
            reference_images = _collect_raw_image_names(reference_dir)
            if reference_images:
                reason += (
                    f"; dispersion still has {len(reference_images)} raw file(s), "
                    "so the swisser folder likely already contains rendered clips."
                )
        return False, reason

    try:
        reference_dir = resolve_path(DISPERSION_REFERENCE_DIR)
    except FileNotFoundError:
        return True, None

    reference_images = _collect_raw_image_names(reference_dir)
    if not reference_images:
        return True, None
    if swisser_images == reference_images:
        return True, None
    # The sets differ, but raw images remain in swisser.
    return True, None


def main() -> None:
    wait_seconds = _read_wait_seconds()

    if should_fetch_html():
        run_python_script("Fetch Swisser HTML", GET_HTML_SCRIPT)
    else:
        print("\n==> Fetch Swisser HTML")
        if os.environ.get("SWISSER_SKIP_HTML"):
            detail = "Skipping (SWISSER_SKIP_HTML requested no download)."
        elif html_exports_available():
            weekday_name = date.today().strftime("%A")
            detail = f"Skipping (using existing HTML because today is {weekday_name})."
        else:
            detail = "Skipping (HTML download disabled)."
        print(f"    {detail}")

    run_python_script("Create clap-based XML", CLAP_XML_GENERATOR_SCRIPT)
    latest_xml = latest_file(CLAP_XML_OUTPUT_DIR, ("*_program12.xml", "*.xml"))
    print(f"    Latest XML detected: {latest_xml}")

    run_python_script(
        "Import XML into Premiere",
        IMPORT_XML_SCRIPT,
        ("--xml", str(latest_xml)),
    )

    wait_with_updates("Premiere processing pause", wait_seconds)

    run_python_script("Export CSV from Premiere", CSV_EXPORT_SCRIPT)
    ensure_recent_clap_csv()
    run_python_script("Post Clap Comparser", POST_CLAP_COMPARER_SCRIPT)
    run_image_processors, skip_reason = insert_image_processors_needed()
    if run_image_processors:
        run_python_script("Round Cutter shadows", ROUND_SHADOW_SCRIPT)
        run_python_script("Animator for Swisser", ANIMATOR_SCRIPT)
    else:
        skip_detail = skip_reason or "swisser insert folder already contains rendered clips."
        print("\n==> Round Cutter shadows")
        print(f"    Skipping ({skip_detail})")
        print("\n==> Animator for Swisser")
        print(f"    Skipping ({skip_detail})")
    run_python_script("Precise placer renamer", PRECISE_RENAMER_SCRIPT)

    run_python_script(
        "Create final insert XML",
        XML_INSERTOR_SCRIPT,
        ("--reference-xml", str(latest_xml)),
    )
    latest_insert_xml = latest_file(
        XML_INSERTOR_OUTPUT_DIR,
        ("*_precise_inserts.xml", "*.xml"),
    )
    print(f"    Latest insert XML detected: {latest_insert_xml}")
    run_python_script(
        "Restart Premiere and import insert XML",
        SECOND_IMPORT_SCRIPT,
        ("--xml", str(latest_insert_xml)),
    )

    print("\nPipeline completed successfully.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Groq pipeline variant that consumes Swisser HTML references for inserts."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Iterable, Sequence


PYTHON_BIN = os.environ.get("PIPE_PYTHON_BIN", "python3.11")

# Groq transcription paths.
GROQ_VIDEO_TO_AUDIO_SCRIPT = Path("~/Desktop/code/code_video/groq/program/video_to_audio.py")
GROQ_NOCLAP_SCRIPT = Path("~/Desktop/code/code_video/groq/program/groq_noclap_csv_maker.py")
GROQ_CLAP_SCRIPT = Path("~/Desktop/code/code_video/groq/program/groq_clap_csv_maker.py")
GROQ_CLAP_OUTPUT_DIR = Path("~/Desktop/code/code_video/groq/output/post_clap_output")
GROQ_NOCLAP_OUTPUT_DIR = Path("~/Desktop/code/code_video/groq/output/no_clap_output")
GROQ_AUDIO_OUTPUT_DIR = Path("~/Desktop/code/code_video/groq/output/audio")
GROQ_PRECISE_PLACER_SCRIPT = Path("~/Desktop/code/code_video/precise_placer/program/groq_precise_placer.py")
GROQ_STEP1_SCRIPT = Path("~/Desktop/code/code_video/Comparser/program/groq_no_html_comparser_step1.py")
GROQ_KEY_IDENTIFYER_SCRIPT = Path("~/Desktop/code/code_video/Comparser/program/post_comparser_key_identifyer.py")
STEP1_OUTPUT_DIR = Path("~/Desktop/code/code_video/Comparser/output/first_comparser_output")

# Universal HTML + insert tooling.
UNIVERSAL_PIPE_DIR = Path("~/Desktop/code/code_video/swisser/Universal_pipe")
UNIVERSAL_RUSH_DIR = UNIVERSAL_PIPE_DIR / "Rush"
UNIVERSAL_INSERT_DIR = UNIVERSAL_PIPE_DIR / "Insert"
UNIVERSAL_HTML_DIR = UNIVERSAL_PIPE_DIR / "html"
DISPERSION_REFERENCE_DIR = Path("~/Downloads/dispersion")

INSERT_DOWNLOADER_SCRIPT = Path("~/Desktop/code/code_video/Insert_downloader/program/unified_downloader.py")
INSERT_DOWNLOADER_INPUT_DIR = Path("~/Desktop/code/code_video/Insert_downloader/input")
INSERT_DOWNLOADER_OUTPUT_DIR = Path("~/Desktop/code/code_video/Insert_downloader/output")
INSERT_EDITOR_OUTPUT_ROOT = Path("~/Desktop/code/code_video/Insert_editor/output")
PAPER_INSERT_ANIMATOR_SCRIPT = Path(
    "~/Desktop/code/code_video/Insert_editor/program/animator_for_paper_articles_left_side.py"
)

UNIVERSAL_GENERATOR_SCRIPT = Path(
    "~/Desktop/code/code_video/xml_editor_after_comparser/program/universal_generate_premiere_xml.py"
)
UNIVERSAL_GENERATOR_OUTPUT_DIR = Path("~/Desktop/code/code_video/xml_editor_after_comparser/output")
UNIFIED_INSERT_CREATOR_SCRIPT = Path("~/Desktop/code/code_video/insert_creator/program/unified_insert_creator.py")
PROGRAM6_UNIVERSAL_SCRIPT = Path("~/Desktop/code/code_video/xml_insertor/program/program6_universal.py")
XML_INSERTOR_OUTPUT_DIR = Path("~/Desktop/code/code_video/xml_insertor/output")
COMPARER_OUTPUT_DIR = Path("~/Desktop/code/code_video/Comparser/output/second_comparser_output")
PREMIERE_XML_OUTPUT_DIR = Path("~/Desktop/code/code_video/premiere_automator/output/xml")

USE_CLAP_ENV = "GROQ_PIPE_USE_CLAP"

RAW_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mxf", ".m4v", ".avi", ".mkv"}
DOWNLOADER_VIDEO_EXTENSIONS = VIDEO_EXTENSIONS
INSERT_TIME_PREFIX_PATTERN = re.compile(r"^\d+m\d+_")


def _bool_env(var_name: str) -> bool:
    raw = os.environ.get(var_name, "").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def _read_wait_seconds(default: int = 10) -> int:
    raw_value = os.environ.get("SWISSER_TRANSCRIPTION_WAIT_SECONDS")
    if not raw_value:
        return default
    try:
        return max(0, int(raw_value))
    except ValueError:
        return default


def resolve_path(path: Path) -> Path:
    resolved = path.expanduser()
    if not resolved.exists():
        raise FileNotFoundError(f"Missing path: {resolved}")
    return resolved


def run_python_script(step_name: str, script: Path, extra_args: Sequence[str] | None = None) -> None:
    script_path = resolve_path(script)
    args = [PYTHON_BIN, str(script_path)]
    if extra_args:
        args.extend(extra_args)
    print(f"\n==> {step_name}")
    print("    Running:", " ".join(args))
    subprocess.run(args, check=True)


def wait_with_updates(step_name: str, total_seconds: int, tick: int = 30) -> None:
    if total_seconds <= 0:
        return
    print(f"\n==> {step_name}")
    remaining = total_seconds
    while remaining > 0:
        step = min(remaining, tick)
        time.sleep(step)
        remaining -= step
        print(f"    ...{remaining} seconds remaining")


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


def latest_video_file(directory_hint: Path) -> Path:
    directory = resolve_path(directory_hint)
    if not directory.is_dir():
        raise FileNotFoundError(f"Not a directory: {directory}")
    candidates = [
        path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in DOWNLOADER_VIDEO_EXTENSIONS
    ]
    if not candidates:
        raise FileNotFoundError(f"No supported video files found in {directory}")
    candidates.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    return candidates[0]


def _ensure_directory(path: Path) -> Path:
    resolved = path.expanduser()
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def stage_html_for_downloader(html_path: Path) -> Path:
    resolved_html = resolve_path(html_path)
    input_dir = _ensure_directory(INSERT_DOWNLOADER_INPUT_DIR)
    destination = input_dir / resolved_html.name
    if destination.exists():
        try:
            if destination.resolve() == resolved_html.resolve():
                destination.touch()
                return destination
        except FileNotFoundError:
            pass
    shutil.copy2(resolved_html, destination)
    destination.touch()
    return destination


def downloader_output_dir_for_html(html_path: Path) -> Path:
    base = _ensure_directory(INSERT_DOWNLOADER_OUTPUT_DIR)
    return base / html_path.stem


def _reset_directory(path: Path) -> Path:
    resolved = path.expanduser()
    if resolved.exists():
        for child in list(resolved.iterdir()):
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink(missing_ok=True)
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _downloader_asset_pairs(output_dir: Path) -> list[tuple[Path, Path]]:
    asset_pairs: list[tuple[Path, Path]] = []
    for src in output_dir.rglob("*"):
        if not src.is_file() or src.suffix.lower() not in DOWNLOADER_VIDEO_EXTENSIONS:
            continue
        relative = src.relative_to(output_dir)
        if relative.parts and relative.parts[0].lower() == "title_cards":
            relative = Path(relative.name)
        asset_pairs.append((src, relative))
    return asset_pairs


def _canonical_insert_name(name: str) -> str:
    normalized = name.lower().replace("@", "_")
    normalized = INSERT_TIME_PREFIX_PATTERN.sub("", normalized, count=1)
    normalized = re.sub(r"_+", "_", normalized).strip("_")
    return normalized


def _existing_insert_index(insert_dir: Path) -> dict[str, Path]:
    resolved = insert_dir.expanduser()
    if not resolved.exists():
        return {}
    index: dict[str, Path] = {}
    for path in resolved.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in RAW_IMAGE_EXTENSIONS | VIDEO_EXTENSIONS:
            continue
        canonical = _canonical_insert_name(path.name)
        if canonical:
            index.setdefault(canonical, path)
    return index


def insert_assets_ready_for_html(source_html: Path, staged_html: Path, insert_dir: Path) -> bool:
    existing_inserts = _existing_insert_index(insert_dir)
    if not existing_inserts:
        return False
    try:
        html_mtime = resolve_path(source_html).stat().st_mtime
    except (FileNotFoundError, OSError):
        html_mtime = 0.0
    output_dir = downloader_output_dir_for_html(staged_html)
    if not output_dir.exists():
        return False
    asset_pairs = _downloader_asset_pairs(output_dir)
    if not asset_pairs:
        return False
    try:
        newest_output_mtime = max((src.stat().st_mtime for src, _ in asset_pairs), default=0.0)
    except OSError:
        newest_output_mtime = 0.0
    if newest_output_mtime < html_mtime:
        return False
    for _, relative in asset_pairs:
        target = insert_dir.expanduser() / relative
        if target.is_file():
            continue
        canonical = _canonical_insert_name(relative.name)
        match = existing_inserts.get(canonical)
        if not match or not match.is_file():
            return False
    return True


def sync_downloader_assets_into_universal_insert(staged_html: Path, target_dir: Path) -> list[Path]:
    output_dir = downloader_output_dir_for_html(staged_html)
    if not output_dir.exists():
        raise FileNotFoundError(f"Insert downloader output missing: {output_dir}")
    asset_pairs = _downloader_asset_pairs(output_dir)
    if not asset_pairs:
        return []
    target = _reset_directory(target_dir)
    copied: list[Path] = []
    for src, relative in asset_pairs:
        dest = target / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        if src.suffix.lower() in DOWNLOADER_VIDEO_EXTENSIONS:
            copied.append(dest)
    return copied


def _latest_csv(directory: Path) -> Path:
    candidates = sorted(directory.glob("*.csv"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not candidates:
        raise FileNotFoundError(f"No CSV files found in {directory}")
    return candidates[0]


def _derive_audio_path(rush_video: Path) -> Path:
    resolved = GROQ_AUDIO_OUTPUT_DIR.expanduser()
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved / f"{rush_video.stem}.mp3"


def _run_groq_transcription(rush_video: Path) -> Path:
    audio_path = _derive_audio_path(rush_video)
    run_python_script(
        "Extract rush audio for Groq",
        GROQ_VIDEO_TO_AUDIO_SCRIPT,
        (str(rush_video),),
    )
    use_clap = _bool_env(USE_CLAP_ENV)
    transcript_script = GROQ_CLAP_SCRIPT if use_clap else GROQ_NOCLAP_SCRIPT
    transcript_dir = GROQ_CLAP_OUTPUT_DIR if use_clap else GROQ_NOCLAP_OUTPUT_DIR
    step_name = "Groq clap transcription" if use_clap else "Groq transcription"
    run_python_script(step_name, transcript_script, (str(audio_path),))
    return _latest_csv(transcript_dir.expanduser())


def main() -> None:
    wait_seconds = _read_wait_seconds()
    rush_video = latest_video_file(UNIVERSAL_RUSH_DIR)
    print(f"\n==> Groq rush selection\n    Using rush video: {rush_video}")

    latest_html = latest_file(UNIVERSAL_HTML_DIR, ("*.html", "*.htm"))
    staged_html = stage_html_for_downloader(latest_html)
    print("\n==> Prepare insert downloads")
    print(f"    Latest HTML export: {latest_html}")
    print(f"    Downloader input: {staged_html}")
    if insert_assets_ready_for_html(latest_html, staged_html, UNIVERSAL_INSERT_DIR):
        print("    Insert assets already synchronized; skipping downloader.")
    else:
        run_python_script("Download insert references", INSERT_DOWNLOADER_SCRIPT)
        run_python_script("Animate paper inserts", PAPER_INSERT_ANIMATOR_SCRIPT)
        copied = sync_downloader_assets_into_universal_insert(staged_html, UNIVERSAL_INSERT_DIR)
        if not copied:
            raise SystemExit("Insert downloader produced no assets; aborting.")
        print(f"    Synced {len(copied)} asset(s) into {UNIVERSAL_INSERT_DIR.expanduser()}")

    try:
        reference_xml = latest_file(PREMIERE_XML_OUTPUT_DIR, ("*.xml",))
        print(f"\n==> Premiere reference\n    Latest XML detected: {reference_xml}")
    except FileNotFoundError:
        reference_xml = None
        print("\n==> Premiere reference\n    No XML detected; universal generator will rely on rush metadata.")

    wait_with_updates("Premiere processing pause", wait_seconds)

    transcript_csv = _run_groq_transcription(rush_video)
    run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Step 1: basic alignment (8 columns) → Comparser/output/first_comparser_output/
    step1_output_dir = STEP1_OUTPUT_DIR.expanduser()
    step1_output_dir.mkdir(parents=True, exist_ok=True)
    step1_csv_path = step1_output_dir / f"{rush_video.stem}_{run_timestamp}_step1.csv"
    step1_args = ["--csv", str(transcript_csv), "--output", str(step1_csv_path)]
    if latest_html:
        step1_args.extend(["--html", str(latest_html)])
    run_python_script("Comparser step 1 (basic alignment)", GROQ_STEP1_SCRIPT, tuple(step1_args))

    # Step 2: full enrichment (CTA/Zoom + nouns + HTML metrics) → Comparser/output/second_comparser_output/
    final_comparer_path = (
        COMPARER_OUTPUT_DIR / f"{rush_video.stem}_{run_timestamp}_groq_html_comparison.csv"
    ).expanduser()
    final_comparer_path.parent.mkdir(parents=True, exist_ok=True)
    key_id_args = ["--input", str(step1_csv_path), "--output", str(final_comparer_path)]
    if latest_html:
        key_id_args.extend(["--html", str(latest_html)])
    run_python_script("Comparser step 2 (key identifier / enrichment)", GROQ_KEY_IDENTIFYER_SCRIPT, tuple(key_id_args))

    run_python_script(
        "Align inserts via groq_precise_placer",
        GROQ_PRECISE_PLACER_SCRIPT,
        ("--transcript", str(final_comparer_path)),
    )

    generator_args = [
        "--csv",
        str(final_comparer_path),
        "--media",
        str(rush_video),
    ]
    if reference_xml is not None:
        generator_args.extend(["--reference-xml", str(reference_xml)])
    run_python_script("Generate universal Premiere XML", UNIVERSAL_GENERATOR_SCRIPT, tuple(generator_args))
    latest_universal_xml = latest_file(
        UNIVERSAL_GENERATOR_OUTPUT_DIR,
        ("*_premiere.xml", "*.xml"),
    )
    print(f"    Latest universal XML detected: {latest_universal_xml}")

    run_python_script("Generate Swisser inserts", UNIFIED_INSERT_CREATOR_SCRIPT)
    run_python_script(
        "Bake inserts into duplicate sequence",
        PROGRAM6_UNIVERSAL_SCRIPT,
        ("--reference-xml", str(latest_universal_xml)),
    )
    latest_insertor_xml = latest_file(XML_INSERTOR_OUTPUT_DIR, ("*.xml",))
    print(f"    Latest insertor XML detected: {latest_insertor_xml}")

    print("\nGroq + HTML pipeline completed successfully (Premiere import skipped by request).")


if __name__ == "__main__":
    main()

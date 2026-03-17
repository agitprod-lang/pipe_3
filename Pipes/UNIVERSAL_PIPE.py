#!/usr/bin/env python3
"""Pipeline runner that mirrors the AR NO-OTIO workflow but targets Universal_pipe assets."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, Sequence


PYTHON_BIN = os.environ.get("PIPE_PYTHON_BIN", "python3.11")


HTML_OUTPUT_DIR = Path("~/Desktop/code/code_video/swisser/get_html/output")
GET_HTML_SCRIPT = Path("~/Desktop/code/code_video/swisser/get_html/main.py")

PREMIERE_XML_OUTPUT_DIR = Path(
    "~/Desktop/code/code_video/premiere_automator/output/xml"
)
TIMELINE_HANDLER_SCRIPT = Path("~/Desktop/code/code_video/premiere_automator/program/timeline_handler.py")
PREMIERE_CSV_OUTPUT_DIR = Path("~/Desktop/code/code_video/premiere_automator/output/csv")
UNIVERSAL_XML_OPENER_SCRIPT = Path("~/Desktop/code/code_video/premiere_automator/program/universal_xml_opener.py")

UNIVERSAL_COMPARER_SCRIPT = Path(
    "~/Desktop/code/code_video/Comparser/program/universal_comparser_comment_subcribe_tipee_intro_zoom.py"
)

UNIVERSAL_GENERATOR_SCRIPT = Path(
    "~/Desktop/code/code_video/xml_editor_after_comparser/program/universal_generate_premiere_xml.py"
)
UNIVERSAL_GENERATOR_OUTPUT_DIR = Path("~/Desktop/code/code_video/xml_editor_after_comparser/output")
SECOND_IMPORT_SCRIPT = Path("~/Desktop/code/code_video/xml_insertor/program/second_import_xml_in_premiere.py")
PROGRAM6_UNIVERSAL_SCRIPT = Path("~/Desktop/code/code_video/xml_insertor/program/program6_universal.py")
XML_INSERTOR_OUTPUT_DIR = Path("~/Desktop/code/code_video/xml_insertor/output")
COMPARER_OUTPUT_DIR = Path(
    "~/Desktop/code/code_video/Comparser/output/first_comparser_output"
)
INSERT_DOWNLOADER_SCRIPT = Path("~/Desktop/code/code_video/Insert_downloader/program/unified_downloader.py")
INSERT_DOWNLOADER_INPUT_DIR = Path("~/Desktop/code/code_video/Insert_downloader/input")
INSERT_DOWNLOADER_OUTPUT_DIR = Path("~/Desktop/code/code_video/Insert_downloader/output")
INSERT_EDITOR_OUTPUT_ROOT = Path("~/Desktop/code/code_video/Insert_editor/output")
PAPER_INSERT_ANIMATOR_SCRIPT = Path(
    "~/Desktop/code/code_video/Insert_editor/program/animator_for_paper_articles_left_side.py"
)
PRECISE_RENAMER_SCRIPT = Path(
    "~/Desktop/code/code_video/precise_placer/program/independant_precise_renamer_with_extract.py"
)
UNIFIED_INSERT_CREATOR_SCRIPT = Path(
    "~/Desktop/code/code_video/insert_creator/program/unified_insert_creator.py"
)

UNIVERSAL_PIPE_DIR = Path("~/Desktop/code/code_video/swisser/Universal_pipe")
UNIVERSAL_RUSH_DIR = UNIVERSAL_PIPE_DIR / "Rush"
UNIVERSAL_INSERT_DIR = UNIVERSAL_PIPE_DIR / "Insert"
UNIVERSAL_HTML_DIR = UNIVERSAL_PIPE_DIR / "html"
DISPERSION_REFERENCE_DIR = Path("~/Downloads/dispersion")
PREMIERE_CSV_MAX_AGE_HOURS = 10
RAW_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mxf", ".m4v", ".avi", ".mkv"}
DOWNLOADER_ASSET_EXTENSIONS = RAW_IMAGE_EXTENSIONS | VIDEO_EXTENSIONS
FETCH_HTML_WEEKDAYS = {0, 1, 2}  # Mon-Wed
PREMIERE_PAUSE_SECONDS = 10
INSERT_TIME_PREFIX_PATTERN = re.compile(r"^\d+m\d+_")


def _read_wait_seconds(default: int = PREMIERE_PAUSE_SECONDS) -> int:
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
    weekday = date.today().weekday()
    if weekday in FETCH_HTML_WEEKDAYS:
        return True
    # Outside Mon-Wed we prefer reusing existing HTML exports.
    # If none exist, fall back to fetching so the pipeline can proceed.
    return not html_exports_available()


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


def latest_video_file(directory_hint: Path) -> Path:
    directory = resolve_path(directory_hint)
    if not directory.is_dir():
        raise FileNotFoundError(f"Not a directory: {directory}")
    candidates = [
        path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
    ]
    if not candidates:
        raise FileNotFoundError(f"No supported video files found in {directory}")
    return max(candidates, key=lambda path: path.stat().st_mtime)


def _ensure_directory(path: Path) -> Path:
    resolved = path.expanduser()
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def stage_html_for_downloader(html_path: Path) -> Path:
    """Copy or reference the latest HTML for the insert downloader input folder."""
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
                child.unlink()
    else:
        resolved.mkdir(parents=True, exist_ok=True)
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _downloader_asset_pairs(output_dir: Path) -> list[tuple[Path, Path]]:
    """Return (source, relative_target) pairs for downloader assets."""
    allowed_exts = {ext.lower() for ext in VIDEO_EXTENSIONS}
    asset_pairs: list[tuple[Path, Path]] = []
    for src in output_dir.rglob("*"):
        if not src.is_file() or src.suffix.lower() not in allowed_exts:
            continue
        relative = src.relative_to(output_dir)
        if relative.parts and relative.parts[0].lower() == "title_cards":
            # Flatten title cards so they land directly in the Insert directory.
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
        if path.suffix.lower() not in DOWNLOADER_ASSET_EXTENSIONS:
            continue
        canonical = _canonical_insert_name(path.name)
        if not canonical:
            continue
        index.setdefault(canonical, path)
    return index


def insert_assets_ready_for_html(source_html: Path, staged_html: Path, insert_dir: Path) -> bool:
    """Check if the Insert directory already holds clips for the staged HTML."""
    manual_override = bool(os.environ.get("SWISSER_ASSUME_INSERTS_READY"))
    existing_inserts = _existing_insert_index(insert_dir)
    if manual_override and not existing_inserts:
        raise SystemExit(
            "error: SWISSER_ASSUME_INSERTS_READY requested but no insert assets were found in "
            f"{insert_dir.expanduser()}."
        )
    try:
        html_mtime = resolve_path(source_html).stat().st_mtime
    except (FileNotFoundError, OSError):
        if manual_override and existing_inserts:
            print("    Manual override active; proceeding without HTML timestamp check.")
            return True
        return False
    output_dir = downloader_output_dir_for_html(staged_html)
    if not output_dir.exists():
        if manual_override and existing_inserts:
            print("    Manual override active; downloader output missing but insert clips exist.")
            return True
        return False
    asset_pairs = _downloader_asset_pairs(output_dir)
    if not asset_pairs:
        if manual_override and existing_inserts:
            print("    Manual override active; downloader output empty but insert clips exist.")
            return True
        return False
    try:
        newest_output_mtime = max((src.stat().st_mtime for src, _ in asset_pairs), default=0)
    except OSError:
        if manual_override and existing_inserts:
            print("    Manual override active; downloader outputs unreadable but insert clips exist.")
            return True
        return False
    if newest_output_mtime < html_mtime and not manual_override:
        return False
    resolved_insert = insert_dir.expanduser()
    renamed_hits = 0
    missing: list[str] = []
    for _, relative in asset_pairs:
        target = resolved_insert / relative
        if target.is_file():
            continue
        canonical = _canonical_insert_name(relative.name)
        match = existing_inserts.get(canonical)
        if match is not None and match.is_file():
            renamed_hits += 1
            continue
        missing.append(relative.name)
    if missing:
        if manual_override:
            sample = ", ".join(missing[:3])
            raise SystemExit(
                "error: SWISSER_ASSUME_INSERTS_READY requested but the Insert folder "
                f"is missing {len(missing)} asset(s); e.g. {sample}"
            )
        return False
    if renamed_hits:
        print(f"    Reusing {renamed_hits} renamed insert(s) already present in {resolved_insert}")
    return True


def sync_downloader_assets_into_universal_insert(staged_html: Path, target_dir: Path) -> list[Path]:
    """Copy downloader outputs for the staged HTML into the Universal insert directory."""
    output_dir = downloader_output_dir_for_html(staged_html)
    if not output_dir.exists():
        raise FileNotFoundError(f"Insert downloader output missing: {output_dir}")
    asset_pairs = _downloader_asset_pairs(output_dir)
    if not asset_pairs:
        return []
    target = _reset_directory(target_dir)
    copied_assets: list[Path] = []
    for src, relative in asset_pairs:
        dest = target / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        if src.suffix.lower() in DOWNLOADER_ASSET_EXTENSIONS:
            copied_assets.append(dest)
    return copied_assets


def stage_insert_editor_output(html_stem: str) -> Path:
    """Prepare a dedicated Insert Editor output subfolder for this run."""
    root = _ensure_directory(INSERT_EDITOR_OUTPUT_ROOT)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = root / f"{html_stem}_{timestamp}"
    destination.mkdir(parents=True, exist_ok=True)
    return destination


def copy_editor_outputs_into_universal(source_dir: Path, target_dir: Path) -> int:
    """Copy processed Insert Editor assets into the universal insert folder."""
    copied = 0
    for file_path in source_dir.iterdir():
        if not file_path.is_file():
            continue
        suffix = file_path.suffix.lower()
        name = file_path.name
        # Keep original videos regardless of naming
        if suffix in VIDEO_EXTENSIONS:
            if "_Logo" in name:
                continue
            shutil.copy2(file_path, target_dir / name)
            copied += 1
        # Keep any PNGs that aren't tagged as logo/title
        elif suffix == ".png" and "_Titre" not in name and "_Logo" not in name:
            shutil.copy2(file_path, target_dir / name)
            copied += 1
    return copied


def ensure_recent_premiere_csv(max_age_hours: int = PREMIERE_CSV_MAX_AGE_HOURS) -> Path:
    """Abort if Premiere Automator output lacks a sufficiently recent CSV."""
    directory = resolve_path(PREMIERE_CSV_OUTPUT_DIR)
    if not directory.is_dir():
        raise SystemExit(f"error: Premiere CSV output directory missing: {directory}")
    if max_age_hours <= 0:
        max_age_hours = PREMIERE_CSV_MAX_AGE_HOURS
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
            f"error: no CSV files found in {directory}; run timeline_handler export before continuing."
        )
    candidates.sort(key=lambda item: item[0], reverse=True)
    latest_mtime, latest_path = candidates[0]
    if latest_mtime < cutoff:
        age_hours = (time.time() - latest_mtime) / 3600
        raise SystemExit(
            "error: the newest CSV in "
            f"{directory} is {age_hours:.1f}h old; universal_comparser_step_1.py requires a file "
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


def insert_image_processors_needed(raw_source_dir: Path | None = None) -> tuple[bool, str | None]:
    candidate_dir = raw_source_dir if raw_source_dir is not None else UNIVERSAL_INSERT_DIR
    swisser_dir = resolve_path(candidate_dir)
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
                    "so the insert folder likely already contains rendered clips."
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
    rush_video = latest_video_file(UNIVERSAL_RUSH_DIR)
    print(f"\n==> Universal rush selection\n    Using rush video: {rush_video}")

    # Swisser HTML downloads are temporarily disabled per request; rely on existing exports instead.
    # if should_fetch_html():
    #     run_python_script("Fetch Swisser HTML", GET_HTML_SCRIPT)
    # else:
    #     print("\n==> Fetch Swisser HTML")
    #     if os.environ.get("SWISSER_SKIP_HTML"):
    #         detail = "Skipping (SWISSER_SKIP_HTML requested no download)."
    #     elif html_exports_available():
    #         weekday_name = date.today().strftime("%A")
    #         detail = f"Skipping (using existing HTML because today is {weekday_name})."
    #     else:
    #         detail = "Skipping (HTML download disabled)."
    #     print(f"    {detail}")
    print("\n==> Fetch Swisser HTML")
    print(
        "    Skipping download; using prepared HTML exports in "
        f"{UNIVERSAL_HTML_DIR.expanduser()}"
    )

    latest_html = latest_file(UNIVERSAL_HTML_DIR, ("*.html", "*.htm"))
    staged_html = stage_html_for_downloader(latest_html)
    print("\n==> Prepare insert downloads")
    print(f"    Latest HTML export: {latest_html}")
    print(f"    Downloader input file: {staged_html}")
    insert_assets_available = insert_assets_ready_for_html(latest_html, staged_html, UNIVERSAL_INSERT_DIR)
    if insert_assets_available:
        print("    Insert assets already detected; skipping download and edit steps.")
    else:
        run_python_script("Download insert references", INSERT_DOWNLOADER_SCRIPT)
        run_python_script("Animate paper inserts for left-side layout", PAPER_INSERT_ANIMATOR_SCRIPT)
        copied_assets = sync_downloader_assets_into_universal_insert(staged_html, UNIVERSAL_INSERT_DIR)
        if not copied_assets:
            raise SystemExit(
                "error: Insert downloader did not produce any assets; "
                f"check {downloader_output_dir_for_html(staged_html)}"
            )
        print(f"    Synced {len(copied_assets)} asset(s) into {UNIVERSAL_INSERT_DIR.expanduser()}")

    run_python_script(
        "Import XML into Premiere",
        UNIVERSAL_XML_OPENER_SCRIPT,
        (),
    )
    latest_xml = latest_file(PREMIERE_XML_OUTPUT_DIR, ("*.xml",))
    print(f"    Latest XML detected: {latest_xml}")

    wait_with_updates("Premiere processing pause", wait_seconds)

    run_python_script("Clean transcript pauses and export CSV", TIMELINE_HANDLER_SCRIPT)
    ensure_recent_premiere_csv()
    run_python_script("Universal Comparser", UNIVERSAL_COMPARER_SCRIPT)
    latest_comparison_csv = latest_file(COMPARER_OUTPUT_DIR, ("*_comparison.csv", "*.csv"))
    run_python_script(
        "Align inserts with transcript via precise renamer",
        PRECISE_RENAMER_SCRIPT,
    )
    generator_args = (
        "--csv",
        str(latest_comparison_csv),
        "--reference-xml",
        str(latest_xml),
        "--media",
        str(rush_video),
    )
    run_python_script(
        "Generate universal Premiere XML",
        UNIVERSAL_GENERATOR_SCRIPT,
        generator_args,
    )
    latest_universal_xml = latest_file(
        UNIVERSAL_GENERATOR_OUTPUT_DIR,
        ("*_premiere.xml", "*.xml"),
    )
    print(f"    Latest universal XML detected: {latest_universal_xml}")
    run_python_script(
        "Generate Swisser inserts via unified_insert_creator",
        UNIFIED_INSERT_CREATOR_SCRIPT,
    )
    run_python_script(
        "Bake inserts into duplicate sequence via program6_universal",
        PROGRAM6_UNIVERSAL_SCRIPT,
        ("--reference-xml", str(latest_universal_xml)),
    )
    latest_insertor_xml = latest_file(XML_INSERTOR_OUTPUT_DIR, ("*.xml",))
    print(f"    Latest insertor XML detected: {latest_insertor_xml}")
    run_python_script(
        "Restart Premiere and import universal XML",
        SECOND_IMPORT_SCRIPT,
        ("--xml", str(latest_insertor_xml)),
    )

    print("\nPipeline completed successfully.")


if __name__ == "__main__":
    main()

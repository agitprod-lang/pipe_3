#!/usr/bin/env python3
"""Groq-driven variant of the universal pipeline with no HTML dependency."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import UNIVERSAL_PIPE as base


GROQ_VIDEO_TO_AUDIO_SCRIPT = Path(
    "~/Desktop/code/code_video/groq/program/video_to_audio.py"
)
GROQ_NOCLAP_SCRIPT = Path(
    "~/Desktop/code/code_video/groq/program/groq_noclap_csv_maker.py"
)
GROQ_CLAP_SCRIPT = Path(
    "~/Desktop/code/code_video/groq/program/groq_clap_csv_maker.py"
)
GROQ_COMPARER_SCRIPT = Path(
    "~/Desktop/code/code_video/Comparser/program/groq_comparser.py"
)
GROQ_PRECISE_PLACER_SCRIPT = Path(
    "~/Desktop/code/code_video/precise_placer/program/groq_precise_placer.py"
)
GROQ_AUDIO_OUTPUT_DIR = Path(
    "~/Desktop/code/code_video/groq/output/audio"
)
GROQ_NOCLAP_OUTPUT_DIR = Path(
    "~/Desktop/code/code_video/groq/output/no_clap_output"
)
GROQ_CLAP_OUTPUT_DIR = Path(
    "~/Desktop/code/code_video/groq/output/post_clap_output"
)
USE_CLAP_ENV = "GROQ_PIPE_USE_CLAP"


def _bool_env(var_name: str) -> bool:
    raw = os.environ.get(var_name, "").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def _latest_csv(directory: Path) -> Path:
    return base.latest_file(directory, ("*.csv",))


def _derive_audio_path(rush_video: Path) -> Path:
    resolved = GROQ_AUDIO_OUTPUT_DIR.expanduser()
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved / f"{rush_video.stem}.mp3"


def _run_groq_transcription(rush_video: Path) -> Path:
    """Convert the rush to MP3 and hand it to the Groq transcription scripts."""
    audio_path = _derive_audio_path(rush_video)
    base.run_python_script(
        "Extract rush audio for Groq",
        GROQ_VIDEO_TO_AUDIO_SCRIPT,
        (str(rush_video),),
    )

    use_clap = _bool_env(USE_CLAP_ENV)
    transcript_script = GROQ_CLAP_SCRIPT if use_clap else GROQ_NOCLAP_SCRIPT
    transcript_dir = GROQ_CLAP_OUTPUT_DIR if use_clap else GROQ_NOCLAP_OUTPUT_DIR
    step_name = "Groq clap transcription" if use_clap else "Groq transcription"
    base.run_python_script(step_name, transcript_script, (str(audio_path),))
    return _latest_csv(transcript_dir)


def main() -> None:
    wait_seconds = base._read_wait_seconds()
    rush_video = base.latest_video_file(base.UNIVERSAL_RUSH_DIR)
    print(f"\n==> Groq rush selection\n    Using rush video: {rush_video}")

    print("\n==> Prepare inserts")
    print("    Skipping Swisser HTML download and insert downloader steps for Groq mode.")

    try:
        reference_xml = base.latest_file(base.PREMIERE_XML_OUTPUT_DIR, ("*.xml",))
        print(f"    Latest reference XML detected: {reference_xml}")
    except FileNotFoundError:
        reference_xml = None
        print("    No reference XML detected; falling back to rush metadata for XML generation.")

    base.wait_with_updates("Premiere processing pause", wait_seconds)

    transcript_csv = _run_groq_transcription(rush_video)
    run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    final_comparer_path = (base.COMPARER_OUTPUT_DIR / f"{rush_video.stem}_{run_timestamp}_groq_comparison.csv").expanduser()
    final_comparer_path.parent.mkdir(parents=True, exist_ok=True)
    base.run_python_script(
        "Groq comparser pipeline",
        GROQ_COMPARER_SCRIPT,
        ("--csv", str(transcript_csv), "--output", str(final_comparer_path)),
    )
    legacy_comparer_dir = base.COMPARER_OUTPUT_DIR.parent.expanduser()
    legacy_comparer_dir.mkdir(parents=True, exist_ok=True)
    legacy_comparer_path = legacy_comparer_dir / final_comparer_path.name
    try:
        if legacy_comparer_path.resolve() != final_comparer_path.resolve():
            import shutil

            shutil.copy2(final_comparer_path, legacy_comparer_path)
    except (OSError, RuntimeError):
        pass

    latest_comparison_csv = final_comparer_path
    base.run_python_script(
        "Align inserts with transcript via groq_precise_placer",
        GROQ_PRECISE_PLACER_SCRIPT,
        ("--transcript", str(latest_comparison_csv)),
    )
    generator_args = [
        "--csv",
        str(latest_comparison_csv),
        "--media",
        str(rush_video),
    ]
    if reference_xml is not None:
        generator_args.extend(["--reference-xml", str(reference_xml)])
    base.run_python_script(
        "Generate universal Premiere XML",
        base.UNIVERSAL_GENERATOR_SCRIPT,
        tuple(generator_args),
    )
    latest_universal_xml = base.latest_file(
        base.UNIVERSAL_GENERATOR_OUTPUT_DIR,
        ("*_premiere.xml", "*.xml"),
    )
    print(f"    Latest universal XML detected: {latest_universal_xml}")
    base.run_python_script(
        "Generate Swisser inserts via unified_insert_creator",
        base.UNIFIED_INSERT_CREATOR_SCRIPT,
    )
    base.run_python_script(
        "Bake inserts into duplicate sequence via program6_universal",
        base.PROGRAM6_UNIVERSAL_SCRIPT,
        ("--reference-xml", str(latest_universal_xml)),
    )
    latest_insertor_xml = base.latest_file(base.XML_INSERTOR_OUTPUT_DIR, ("*.xml",))
    print(f"    Latest insertor XML detected: {latest_insertor_xml}")

    print("\nGroq pipeline completed successfully (Premiere import skipped by request).")


if __name__ == "__main__":
    main()

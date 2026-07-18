"""Transcribe pipeline audio and build source subtitles.

Standalone usage: ``python -m stages.transcribe INPUT_AUDIO WORK_DIR``.
Requires ``OPENAI_API_KEY`` and calls the real OpenAI ``whisper-1`` API.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from common.srt import write_srt


LOGGER = logging.getLogger(__name__)


def _field(value: Any, name: str) -> Any:
    if isinstance(value, dict):
        return value[name]
    return getattr(value, name)


def transcribe_audio(
    input_path: str | Path,
    work_dir: str | Path,
    logger: logging.Logger = LOGGER,
) -> list[dict[str, Any]]:
    """Transcribe audio with whisper-1 and persist JSON plus source SRT."""
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("Install the 'openai' package to run transcription") from exc

    source = Path(input_path)
    if not source.is_file():
        raise FileNotFoundError(f"Input audio does not exist: {source}")
    output_dir = Path(work_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Transcribing %s with whisper-1 (verbose_json)", source)
    with source.open("rb") as audio_file:
        response = OpenAI().audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

    raw_segments = _field(response, "segments")
    if not raw_segments:
        raise RuntimeError("whisper-1 returned no timestamped segments")
    segments = [
        {
            "id": int(_field(segment, "id")),
            "start": float(_field(segment, "start")),
            "end": float(_field(segment, "end")),
            "text": str(_field(segment, "text")).strip(),
        }
        for segment in raw_segments
    ]
    for segment in segments:
        if segment["end"] <= segment["start"]:
            raise RuntimeError(f"whisper-1 returned invalid timing for segment {segment['id']}")

    segments_path = output_dir / "segments.json"
    segments_path.write_text(
        json.dumps(segments, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_srt(segments, output_dir / "source.srt")
    logger.info("Wrote %d segments to %s", len(segments), segments_path)
    return segments


def run(ctx: Any) -> list[dict[str, Any]]:
    """Run stage 2 with a pipeline ``StageContext``."""
    work_dir = Path(ctx.work_dir)
    return transcribe_audio(
        work_dir / "audio.mp3", work_dir, getattr(ctx, "logger", LOGGER)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_audio", type=Path)
    parser.add_argument("work_dir", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    transcribe_audio(args.input_audio, args.work_dir)


if __name__ == "__main__":
    main()

"""Extract pipeline audio.

Standalone usage: ``python -m stages.extract INPUT_VIDEO WORK_DIR``.
"""

from __future__ import annotations

import argparse
import logging
import shlex
import subprocess
from pathlib import Path
from typing import Any


LOGGER = logging.getLogger(__name__)


def extract_audio(
    input_path: str | Path,
    work_dir: str | Path,
    logger: logging.Logger = LOGGER,
) -> Path:
    """Extract 16 kHz mono MP3 audio from a video."""
    source = Path(input_path)
    if not source.is_file():
        raise FileNotFoundError(f"Input video does not exist: {source}")
    destination = Path(work_dir) / "audio.mp3"
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(source),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        str(destination),
    ]
    logger.info("Running ffmpeg: %s", shlex.join(command))
    subprocess.run(command, check=True)
    return destination


def run(ctx: Any) -> Path:
    """Run stage 1 with a pipeline ``StageContext``."""
    return extract_audio(ctx.input_path, ctx.work_dir, getattr(ctx, "logger", LOGGER))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_video", type=Path)
    parser.add_argument("work_dir", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    extract_audio(args.input_video, args.work_dir)


if __name__ == "__main__":
    main()

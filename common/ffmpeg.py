"""Logged subprocess wrappers for ffmpeg and ffprobe."""

from __future__ import annotations

import logging
import shlex
import subprocess
from pathlib import Path
from typing import Sequence


def run_command(
    command: Sequence[str | Path],
    *,
    logger: logging.Logger | None = None,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run a media command, logging its full shell-readable command line."""

    argv = [str(part) for part in command]
    active_logger = logger or logging.getLogger(__name__)
    active_logger.info("Running: %s", shlex.join(argv))
    return subprocess.run(
        argv,
        check=True,
        text=True,
        capture_output=capture_output,
    )


def ffmpeg(*args: str | Path, logger: logging.Logger | None = None) -> None:
    run_command(("ffmpeg", "-hide_banner", "-y", *args), logger=logger)


def ffprobe(*args: str | Path, logger: logging.Logger | None = None) -> str:
    result = run_command(
        ("ffprobe", "-v", "error", *args),
        logger=logger,
        capture_output=True,
    )
    return result.stdout.strip()

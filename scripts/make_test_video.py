#!/usr/bin/env python3
"""Generate assets/testclip.mp4 with color bars and real OpenAI Japanese TTS."""

from __future__ import annotations

import logging
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.ffmpeg import ffmpeg
from common.openai_util import get_openai_client, with_rate_limit_retry

OUTPUT = ROOT / "assets" / "testclip.mp4"
NARRATION = (
    "こんにちは。これは、動画を一度撮影するだけで、世界中の言語へ届けるための、"
    "吹き替えテストです。音声のタイミングと字幕を確認しながら、新しい作品を一緒に作りましょう。"
)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logger = logging.getLogger("make-test-video")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="fukikaeru-") as temp_dir:
        narration_path = Path(temp_dir) / "narration.mp3"
        client = get_openai_client()

        def synthesize() -> None:
            logger.info("Requesting Japanese narration from gpt-4o-mini-tts")
            with client.audio.speech.with_streaming_response.create(
                model="gpt-4o-mini-tts",
                voice="coral",
                input=NARRATION,
                instructions="Speak naturally in Japanese with a warm, clear presentation style.",
                response_format="mp3",
            ) as response:
                response.stream_to_file(narration_path)

        with_rate_limit_retry(synthesize, logger=logger)
        ffmpeg(
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=1280x720:rate=30:duration=20",
            "-i",
            narration_path,
            "-filter_complex",
            "[1:a]apad=whole_dur=20[a]",
            "-map",
            "0:v:0",
            "-map",
            "[a]",
            "-t",
            "20",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            OUTPUT,
            logger=logger,
        )
    logger.info("Created %s", OUTPUT)


if __name__ == "__main__":
    main()

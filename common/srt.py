"""Build and parse SubRip subtitle files."""

from __future__ import annotations

import re
import textwrap
from pathlib import Path
from typing import Any, Iterable


_TIMING_RE = re.compile(
    r"^(?P<start>\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+"
    r"(?P<end>\d{2}:\d{2}:\d{2},\d{3})$"
)


def format_timestamp(seconds: float) -> str:
    """Format non-negative seconds as an SRT timestamp."""
    if seconds < 0:
        raise ValueError("SRT timestamps cannot be negative")
    total_ms = round(seconds * 1000)
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, milliseconds = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"


def parse_timestamp(value: str) -> float:
    """Parse an SRT timestamp into seconds."""
    match = re.fullmatch(r"(\d{2}):(\d{2}):(\d{2}),(\d{3})", value)
    if match is None:
        raise ValueError(f"Invalid SRT timestamp: {value!r}")
    hours, minutes, seconds, milliseconds = map(int, match.groups())
    if minutes >= 60 or seconds >= 60:
        raise ValueError(f"Invalid SRT timestamp: {value!r}")
    return hours * 3600 + minutes * 60 + seconds + milliseconds / 1000


def wrap_subtitle(text: str, width: int = 42) -> list[str]:
    """Wrap subtitle text without discarding whitespace or long CJK runs."""
    if width <= 0:
        raise ValueError("Subtitle width must be positive")
    lines: list[str] = []
    for source_line in text.strip().splitlines() or [""]:
        lines.extend(
            textwrap.wrap(
                source_line,
                width=width,
                break_long_words=True,
                break_on_hyphens=False,
                replace_whitespace=True,
                drop_whitespace=True,
            )
            or [""]
        )
    return lines


def build_srt(segments: Iterable[dict[str, Any]], width: int = 42) -> str:
    """Return SRT text for timestamped segment dictionaries."""
    blocks: list[str] = []
    for index, segment in enumerate(segments, start=1):
        start = float(segment["start"])
        end = float(segment["end"])
        if end <= start:
            raise ValueError(f"Segment {segment.get('id', index)!r} has invalid timing")
        lines = wrap_subtitle(str(segment["text"]), width)
        blocks.append(
            "\n".join(
                [
                    str(index),
                    f"{format_timestamp(start)} --> {format_timestamp(end)}",
                    *lines,
                ]
            )
        )
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def write_srt(
    segments: Iterable[dict[str, Any]], path: str | Path, width: int = 42
) -> Path:
    """Write segments as UTF-8 SRT and return the output path."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(build_srt(segments, width), encoding="utf-8")
    return output


def parse_srt(source: str | Path) -> list[dict[str, Any]]:
    """Parse SRT text, or a path to an SRT file, into segment dictionaries."""
    if isinstance(source, Path):
        content = source.read_text(encoding="utf-8-sig")
    else:
        possible_path = Path(source)
        if "\n" not in source and possible_path.is_file():
            content = possible_path.read_text(encoding="utf-8-sig")
        else:
            content = source.lstrip("\ufeff")

    normalized = content.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []

    segments: list[dict[str, Any]] = []
    for block in re.split(r"\n[ \t]*\n", normalized):
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].strip().isdigit():
            raise ValueError(f"Invalid SRT block: {block!r}")
        match = _TIMING_RE.fullmatch(lines[1].strip())
        if match is None:
            raise ValueError(f"Invalid SRT timing line: {lines[1]!r}")
        start = parse_timestamp(match.group("start"))
        end = parse_timestamp(match.group("end"))
        if end <= start:
            raise ValueError(f"SRT entry {lines[0].strip()} has invalid timing")
        segments.append(
            {
                "id": int(lines[0].strip()),
                "start": start,
                "end": end,
                "text": "\n".join(lines[2:]),
            }
        )
    return segments

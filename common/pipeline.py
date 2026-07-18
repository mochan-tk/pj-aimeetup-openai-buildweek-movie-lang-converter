"""Shared pipeline context and ordered stage registry."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol, Sequence


class Logger(Protocol):
    """The logging surface required by pipeline stages."""

    def info(self, message: str, *args: object) -> None: ...

    def error(self, message: str, *args: object) -> None: ...


@dataclass(frozen=True)
class StageContext:
    """Filesystem and run state passed to every stage's ``run(ctx)``."""

    input_path: Path
    target_languages: tuple[str, ...]
    work_dir: Path
    output_dir: Path
    logger: Logger
    language: str | None = None

    @property
    def language_work_dir(self) -> Path:
        """Return the current language's persistent intermediate directory."""

        if self.language is None:
            raise ValueError("language_work_dir is only available in a language stage")
        return self.work_dir / self.language

    def for_language(self, language: str) -> "StageContext":
        """Create a language-specific context while retaining shared run state."""

        return replace(self, language=language)

    def ensure_directories(self) -> None:
        """Create persistent work/output directories used by selected stages."""

        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        for language in self.target_languages:
            (self.work_dir / language).mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class StageDefinition:
    number: int
    name: str
    per_language: bool

    @property
    def module_name(self) -> str:
        return f"stages.{self.name}"


STAGES: Sequence[StageDefinition] = (
    StageDefinition(1, "extract", False),
    StageDefinition(2, "transcribe", False),
    StageDefinition(3, "translate", True),
    StageDefinition(4, "tts", True),
    StageDefinition(5, "timing", True),
    StageDefinition(6, "mixdown", True),
    StageDefinition(7, "mux", True),
)


def stages_from(start: int) -> tuple[StageDefinition, ...]:
    """Return the ordered stage suffix beginning at ``start``."""

    if not 1 <= start <= len(STAGES):
        raise ValueError(f"stage must be between 1 and {len(STAGES)}")
    return tuple(stage for stage in STAGES if stage.number >= start)

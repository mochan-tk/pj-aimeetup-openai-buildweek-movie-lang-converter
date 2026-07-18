#!/usr/bin/env python3
"""Run the FUKIKAERU seven-stage dubbing pipeline."""

from __future__ import annotations

import argparse
import importlib
import logging
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from common.pipeline import StageContext, StageDefinition, stages_from


class StageNotImplementedError(RuntimeError):
    """Raised when a stage task has not landed its module yet."""


def parse_languages(value: str) -> tuple[str, ...]:
    languages = tuple(dict.fromkeys(part.strip() for part in value.split(",") if part.strip()))
    if not languages:
        raise argparse.ArgumentTypeError("--to requires at least one language code")
    return languages


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="local source video")
    parser.add_argument("--to", required=True, type=parse_languages, metavar="LANG[,LANG...]")
    parser.add_argument("--from-stage", type=int, default=1, choices=range(1, 8), metavar="N")
    return parser.parse_args()


StageCallable = Callable[[StageContext], Any]
StageLoader = Callable[[StageDefinition], StageCallable]


def load_stage(stage: StageDefinition) -> StageCallable:
    try:
        module = importlib.import_module(stage.module_name)
    except ModuleNotFoundError as exc:
        if exc.name in {"stages", stage.module_name}:
            raise StageNotImplementedError(
                f"stage not implemented yet: {stage.number} ({stage.name})"
            ) from exc
        raise
    run = getattr(module, "run", None)
    if not callable(run):
        raise StageNotImplementedError(
            f"stage not implemented yet: {stage.number} ({stage.name}) is missing run(ctx)"
        )
    return run


def run_pipeline(
    ctx: StageContext,
    start_stage: int,
    stage_loader: StageLoader = load_stage,
) -> dict[str, str]:
    statuses = {language: "pending" for language in ctx.target_languages}
    selected = stages_from(start_stage)

    for stage in (item for item in selected if not item.per_language):
        ctx.logger.info("Stage %d/7: %s", stage.number, stage.name)
        try:
            stage_loader(stage)(ctx)
        except Exception as exc:
            ctx.logger.error("%s", exc)
            reason = f"failed at stage {stage.number} ({stage.name}): {exc}"
            return {language: reason for language in ctx.target_languages}

    language_stages = tuple(item for item in selected if item.per_language)
    for language in ctx.target_languages:
        language_ctx = ctx.for_language(language)
        try:
            for stage in language_stages:
                ctx.logger.info("[%s] Stage %d/7: %s", language, stage.number, stage.name)
                stage_loader(stage)(language_ctx)
        except Exception as exc:
            ctx.logger.error("[%s] %s", language, exc)
            statuses[language] = f"failed at stage {stage.number} ({stage.name}): {exc}"
        else:
            statuses[language] = "completed"
    return statuses


def exit_code_for(statuses: dict[str, str]) -> int:
    """Return success when at least one requested language completed."""

    return 1 if all(status != "completed" for status in statuses.values()) else 0


def main() -> int:
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logger = logging.getLogger("fukikaeru")

    if not args.input.is_file():
        logger.error("input file does not exist: %s", args.input)
        return 2

    ctx = StageContext(
        input_path=args.input.resolve(),
        target_languages=args.to,
        work_dir=Path("work").resolve(),
        output_dir=Path("out").resolve(),
        logger=logger,
    )
    ctx.ensure_directories()

    started = time.monotonic()
    logger.info("Starting at stage %d for: %s", args.from_stage, ", ".join(args.to))
    statuses = run_pipeline(ctx, args.from_stage)
    elapsed = time.monotonic() - started

    print("\nPer-language status summary")
    for language, status in statuses.items():
        print(f"  {language}: {status}")
    print(f"Elapsed time: {elapsed:.2f}s")

    return exit_code_for(statuses)


if __name__ == "__main__":
    sys.exit(main())

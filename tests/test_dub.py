"""Deterministic orchestration tests using injected stage callables."""

from __future__ import annotations

import logging
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from common.pipeline import StageContext, StageDefinition
from dub import exit_code_for, run_pipeline

ROOT = Path(__file__).resolve().parents[1]


class OrchestratorTests(unittest.TestCase):
    def make_context(self, root: Path, languages: tuple[str, ...] = ("en", "ko")) -> StageContext:
        input_path = root / "input.mp4"
        input_path.touch()
        ctx = StageContext(
            input_path=input_path,
            target_languages=languages,
            work_dir=root / "work",
            output_dir=root / "out",
            logger=logging.getLogger("test-dub"),
        )
        ctx.ensure_directories()
        return ctx

    def test_ordering_single_shared_execution_and_language_fan_out(self) -> None:
        calls: list[tuple[int, str | None]] = []

        def loader(stage: StageDefinition):
            def run(ctx: StageContext) -> None:
                calls.append((stage.number, ctx.language))

            return run

        with tempfile.TemporaryDirectory() as directory:
            statuses = run_pipeline(self.make_context(Path(directory)), 1, loader)

        self.assertEqual(
            calls,
            [(1, None), (2, None)]
            + [(stage, "en") for stage in range(3, 8)]
            + [(stage, "ko") for stage in range(3, 8)],
        )
        self.assertEqual(statuses, {"en": "completed", "ko": "completed"})

    def test_partial_failure_is_isolated_and_returns_success(self) -> None:
        calls: list[tuple[int, str | None]] = []

        def loader(stage: StageDefinition):
            def run(ctx: StageContext) -> None:
                calls.append((stage.number, ctx.language))
                if stage.number == 4 and ctx.language == "en":
                    raise RuntimeError("injected en failure")

            return run

        with tempfile.TemporaryDirectory() as directory:
            statuses = run_pipeline(self.make_context(Path(directory)), 1, loader)

        self.assertIn("failed at stage 4", statuses["en"])
        self.assertEqual(statuses["ko"], "completed")
        self.assertEqual(exit_code_for(statuses), 0)
        self.assertIn((7, "ko"), calls)
        self.assertNotIn((5, "en"), calls)

    def test_all_language_failures_return_nonzero(self) -> None:
        def loader(stage: StageDefinition):
            def run(ctx: StageContext) -> None:
                if stage.number == 3:
                    raise RuntimeError(f"injected {ctx.language} failure")

            return run

        with tempfile.TemporaryDirectory() as directory:
            statuses = run_pipeline(self.make_context(Path(directory)), 3, loader)

        self.assertTrue(all(status.startswith("failed") for status in statuses.values()))
        self.assertEqual(exit_code_for(statuses), 1)

    def test_resume_from_stage_five_preserves_earlier_fixture(self) -> None:
        calls: list[tuple[int, str | None]] = []

        def loader(stage: StageDefinition):
            def run(ctx: StageContext) -> None:
                calls.append((stage.number, ctx.language))

            return run

        with tempfile.TemporaryDirectory() as directory:
            ctx = self.make_context(Path(directory), ("en",))
            fixture = ctx.work_dir / "transcript.json"
            fixture.write_bytes(b"persisted-stage-two-fixture")
            before = (fixture.read_bytes(), fixture.stat().st_mtime_ns)

            statuses = run_pipeline(ctx, 5, loader)

            after = (fixture.read_bytes(), fixture.stat().st_mtime_ns)

        self.assertEqual(calls, [(5, "en"), (6, "en"), (7, "en")])
        self.assertEqual(before, after)
        self.assertEqual(statuses["en"], "completed")

    def test_missing_stage_cli_is_clean_and_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "input.mp4"
            input_path.touch()
            result = subprocess.run(
                [sys.executable, str(ROOT / "dub.py"), str(input_path), "--to", "en"],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )

        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("stage not implemented yet", output)
        self.assertIn("en: failed", output)
        self.assertIn("Elapsed time:", output)
        self.assertNotIn("Traceback", output)


if __name__ == "__main__":
    unittest.main()

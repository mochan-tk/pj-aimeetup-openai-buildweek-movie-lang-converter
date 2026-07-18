"""Contract tests for the shared pipeline context and registry."""

from __future__ import annotations

import logging
import tempfile
import unittest
from pathlib import Path

from common.pipeline import STAGES, StageContext, stages_from


class PipelineContractTests(unittest.TestCase):
    def test_registry_matches_the_seven_stage_contract(self) -> None:
        self.assertEqual(
            [(stage.number, stage.name, stage.per_language) for stage in STAGES],
            [
                (1, "extract", False),
                (2, "transcribe", False),
                (3, "translate", True),
                (4, "tts", True),
                (5, "timing", True),
                (6, "mixdown", True),
                (7, "mux", True),
            ],
        )
        self.assertEqual([stage.number for stage in stages_from(5)], [5, 6, 7])

    def test_context_creates_shared_and_language_work_directories(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ctx = StageContext(
                input_path=root / "input.mp4",
                target_languages=("en", "ko"),
                work_dir=root / "work",
                output_dir=root / "out",
                logger=logging.getLogger("test-pipeline"),
            )

            ctx.ensure_directories()

            self.assertTrue(ctx.work_dir.is_dir())
            self.assertTrue(ctx.output_dir.is_dir())
            self.assertTrue((ctx.work_dir / "en").is_dir())
            ko_ctx = ctx.for_language("ko")
            self.assertEqual(ko_ctx.language, "ko")
            self.assertEqual(ko_ctx.language_work_dir, ctx.work_dir / "ko")
            self.assertIsNone(ctx.language)

    def test_stage_range_is_validated(self) -> None:
        for invalid in (0, 8):
            with self.subTest(stage=invalid), self.assertRaises(ValueError):
                stages_from(invalid)


if __name__ == "__main__":
    unittest.main()

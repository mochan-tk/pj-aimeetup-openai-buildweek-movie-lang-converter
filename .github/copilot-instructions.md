# Copilot Repository Instructions

Trust these instructions. Search the codebase only when something here is
missing or demonstrably wrong — and when that happens, propose a fix to this
file as part of your PR (see the retro skill).

`AGENTS.md` at the repository root defines the operating protocol
(persistence rule, record-before-report, verify-before-done, unit of work,
single-writer rule, Ambiguity rule). It applies to you in full. This file
adds the operational details needed to work efficiently in this repository.

## Product — FUKIKAERU

CLI that turns one local video into per-language dubbed deliverables the
creator owns as plain files, using only their own OpenAI API key:

    python dub.py input.mp4 --to en,ko

Per target language `{lang}` it produces, under `out/`:

- `final_{lang}.mp4` — original video (stream copy) + dubbed audio + `mov_text` soft subtitles
- `burned_{lang}.mp4` — subtitles burned into pixels. Mandatory deliverable: Instagram Reels and TikTok accept no SRT sidecar
- `{lang}.srt` — subtitle file
- `dub_{lang}.m4a` — audio-only track for YouTube multi-language audio upload

Pitch: "record once, ship to YouTube, Reels and TikTok in every language."
Read `docs/agreements/requirements.md` (REQ IDs) and
`docs/agreements/adr-0001-pipeline.md` (7-stage pipeline, degradation order,
TTS replaceability) before designing anything.

## Repository layout

- `dub.py` — CLI entry point: `--to`, `--from-stage`, stage runner, per-language fan-out with failure isolation (REQ-008), end-of-run status summary.
- `stages/` — one module per pipeline stage: `extract.py`, `transcribe.py`, `translate.py`, `tts.py`, `timing.py`, `mixdown.py`, `mux.py` (stretch: `vertical.py`).
- `common/` — shared helpers: `pipeline.py` (StageContext, stage registry), `openai_util.py` (client, retry/backoff), `ffmpeg.py` (subprocess wrappers), `srt.py` (SRT build/parse), `synth.py` (Synthesizer protocol, OpenAI adapter).
- `scripts/make_test_video.py` — generates `assets/testclip.mp4` (ffmpeg color bars + gpt-4o-mini-tts Japanese narration) for verification before the real sample lands.
- `assets/` — `sample.mp4` (demo source, committed by the human, may arrive late), `testclip.mp4` (generated, never committed).
- `work/` and `work/{lang}/` — intermediates (segment JSON, per-segment audio, logs). Never committed.
- `out/` — final deliverables. Never committed.
- `docs/agreements/` — reviewed requirements and ADRs (hackathon mode: agreements are written directly; `docs/context/` is unused today).

## Environment setup and validated commands

Run steps in this order. Do not improvise alternative commands when these work.

1. Python 3.11+ (`python3 --version`).
2. `pip install openai` — the only hard Python dependency. Once `requirements.txt` exists, `pip install -r requirements.txt`.
3. `ffmpeg -version && ffprobe -version` — both required. The cloud agent environment installs ffmpeg and Noto CJK fonts via `.github/workflows/copilot-setup-steps.yml`; locally use `brew install ffmpeg` or `apt-get install ffmpeg fonts-noto-cjk`.
4. `OPENAI_API_KEY` must be set. In the cloud agent environment it is provided as a secret and internet access is enabled. Verification runs against real APIs — never mock OpenAI calls or ffmpeg in verification.
5. Test asset policy: while `assets/sample.mp4` is not yet committed, generate the synthetic clip and verify against it with real APIs: `python scripts/make_test_video.py` → `assets/testclip.mp4` (about 20 s, 1280x720 `testsrc2` color bars + Japanese TTS narration). When `assets/sample.mp4` appears on main, rerun the end-to-end on it.
6. End-to-end: `python dub.py assets/sample.mp4 --to en` (then `--to en,ko`; a 90 s input with two languages must finish in ≤ 10 min, REQ-006).
7. Output checks:
   - `ffprobe -v error -show_entries stream=codec_type,codec_name out/final_en.mp4` → video codec unchanged (stream copy), `aac` audio, `mov_text` subtitle stream.
   - Stage 5 drift table printed with mean ≤ 0.5 s (REQ-007).
   - `ffmpeg -ss 3 -i out/burned_en.mp4 -frames:v 1 frame.png` → frame shows rendered subtitles (no tofu for ja/ko).

## Pipeline stage contract

- Every stage is a module in `stages/` exposing `run(ctx)` where `ctx` is the
  `StageContext` defined in `common/pipeline.py` (input path, target
  languages, work dirs, logger). Stages read inputs from and persist all
  artifacts to `work/` or `work/{lang}/`; nothing lives only in memory
  between stages (enables `--from-stage`, REQ-010).
- `stages/` and `common/` are PEP 420 namespace packages — do **not** create
  `__init__.py` files (keeps task file ownership disjoint).
- Every stage module is independently smoke-testable via
  `python -m stages.<name> <args>`; document the args in the module
  docstring. This lets a task verify its stage before the orchestrator
  exists. If `common/pipeline.py` is not yet on main, code against the
  contract in this section.
- Stages 1-2 run once per input; stages 3-7 run per language inside the
  fan-out. One language's exception is caught, logged, and never stops the
  others (REQ-008).
- TTS goes through the `Synthesizer` protocol in `common/synth.py`
  (ElevenLabs-swappable, see ADR-0001) with `asyncio.Semaphore(5)` and
  exponential backoff on 429 (REQ-011).
- ffmpeg is invoked via `subprocess` (no ffmpeg Python bindings). Log every
  full ffmpeg command line to the stage log before running it.

## Working a Task issue

The Task issue body is your work order. It follows
`.github/ISSUE_TEMPLATE/ai-task.yml` and contains: Objective, Context &
references, Acceptance criteria, Out of scope, File ownership, Verification,
and Routing. Read all of it before writing code.

1. Comment on the issue that you are starting (one line is enough).
2. Work on branch `task/<issue-number>-<short-slug>`. Touch only paths listed
   under **File ownership**.
3. Keep the PR description synchronized with reality: map each acceptance
   criterion to evidence using the table in the PR template.
4. Run every command in the issue's **Verification** section before marking the
   PR ready. If a command fails, fix the cause or report the blocker — never
   delete or weaken the check.
5. If the task turns out to be materially different from its description,
   follow the Ambiguity rule in `AGENTS.md` (comment, label `needs:human` or
   `needs:replan`, stop).
6. Finish with the record-before-report comment on the issue: status, evidence,
   deviations, follow-ups (format in
   `.github/skills/session-orchestration/SKILL.md`).

## Pull request conventions

- Title: imperative mood, mirrors the Task issue title.
- Body: fill `.github/PULL_REQUEST_TEMPLATE.md` completely, including
  `Closes #<n>` and the evidence table.
- Keep PRs reviewable: one Task issue per PR; if the diff exceeds roughly 400
  changed lines outside generated code, propose splitting via `needs:replan`
  instead of pushing on.

## Things that will get your PR rejected

- Diff touches paths outside the issue's File ownership section.
- Acceptance criteria without evidence, or verification commands not run.
- Verification "passed" with mocked OpenAI calls or without ffmpeg actually running.
- Committed `work/`, `out/`, or `assets/testclip.mp4` artifacts.
- Secrets, tokens, or credentials in code or config.
- Modified CI workflows, rulesets, or checks without an explicit mandate.
- Non-English persistent artifacts (code comments, docs, commit messages).

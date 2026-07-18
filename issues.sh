#!/usr/bin/env bash
# issues.sh — file the FUKIKAERU hackathon Task issues (flat list, no Epic).
# Section structure mirrors .github/skills/plan-management/templates/task-body.md.
# File ownership sets are pairwise disjoint so all tasks are parallel-safe.
#
# Usage: bash issues.sh            (inside the repo clone, gh auth done)
#        bash issues.sh -R owner/repo

set -euo pipefail

REPO_ARGS=()
if [[ "${1:-}" == "-R" && -n "${2:-}" ]]; then REPO_ARGS=(--repo "$2"); fi
command -v gh >/dev/null 2>&1 || { echo "error: gh CLI not found" >&2; exit 1; }

# Labels used below (idempotent; full canonical set lives in scripts/setup-labels.sh).
gh label create "type:task" ${REPO_ARGS[@]+"${REPO_ARGS[@]}"} --color "0E8A16" --description "Self-contained work order for one agent session" || true
gh label create "ai:ready" ${REPO_ARGS[@]+"${REPO_ARGS[@]}"} --color "1D76DB" --description "Brief meets the planner quality bar; dispatchable when unblocked" || true
gh label create "exec:cloud" ${REPO_ARGS[@]+"${REPO_ARGS[@]}"} --color "C2E0C6" --description "Route: cloud coding agent — async, parallel, draft PR" || true

new_issue() { # $1=title $2=body
  gh issue create ${REPO_ARGS[@]+"${REPO_ARGS[@]}"} \
    --title "$1" --body "$2" \
    --label "type:task" --label "ai:ready" --label "exec:cloud"
}

# ---------------------------------------------------------------- Task 1
BODY=$(cat <<'ISSUE_EOF'
## Objective

Deliver the `dub.py` CLI orchestrator, the shared stage framework, and the
synthetic test-video generator so every pipeline stage can be developed,
resumed, and verified independently.

## Context & references

- Epic: none (hackathon flat mode)
- Requirements: REQ-001, REQ-006, REQ-008, REQ-010 (docs/agreements/requirements.md)
- Decisions: docs/agreements/adr-0001-pipeline.md; "Pipeline stage contract"
  in .github/copilot-instructions.md (StageContext, namespace packages, no
  `__init__.py`, standalone smoke entries)

## Acceptance criteria

- [ ] `python dub.py <input> --to en,ko` parses, runs stages in ADR order,
      and fans stages 3-7 out per language; an exception in one language is
      caught and reported while the other languages complete (REQ-008); the
      run ends with a per-language status summary and elapsed time (REQ-006
      evidence).
- [ ] `--from-stage <n>` resumes from persisted `work/` intermediates without
      re-running earlier stages (REQ-010).
- [ ] A missing stage module degrades gracefully: the runner reports
      "stage not implemented yet" and exits nonzero instead of crashing
      (lets this task merge before the stage tasks land).
- [ ] `python scripts/make_test_video.py` produces `assets/testclip.mp4`
      (about 20 s, 1280x720 `testsrc2` color bars + gpt-4o-mini-tts Japanese
      narration, real API call).
- [ ] `common/pipeline.py` defines `StageContext` and the stage registry
      exactly as the contract in .github/copilot-instructions.md describes.
- [ ] `requirements.txt` and a README quickstart (command example, expected
      outputs, rough runtime) exist; `.gitignore` covers `work/`, `out/`,
      `assets/testclip.mp4`.

## Out of scope

- Any `stages/*.py` implementation (owned by the stage tasks).
- Translation, TTS, or ffmpeg processing logic beyond what the test-video
  generator itself needs.

## File ownership

- dub.py
- common/pipeline.py
- common/openai_util.py
- common/ffmpeg.py
- scripts/make_test_video.py
- requirements.txt
- README.md
- .gitignore

## Verification

While assets/sample.mp4 is not yet committed, verify with real APIs against a
self-made test video (ffmpeg color bars + gpt-4o-mini-tts narration); rerun on
assets/sample.mp4 once it lands on main.

```bash
pip install openai
python scripts/make_test_video.py            # real gpt-4o-mini-tts call
ffprobe -v error -show_entries format=duration assets/testclip.mp4
python dub.py assets/testclip.mp4 --to en || true
# expected: clean "stage not implemented yet" report + per-language summary
python dub.py assets/testclip.mp4 --to en --from-stage 3 || true
# expected: same, proving the resume path parses and locates work/ dirs
```

## Routing

- Surface: exec:cloud
- Suggested role: default
- Model/reasoning tier: standard
- Parallel-safe: yes — file ownership disjoint from all other tasks; the
  stage contract is fixed in .github/copilot-instructions.md

## Handoff notes

- Stage tasks import `StageContext` from `common/pipeline.py`; until this
  task merges they code against the documented contract and their standalone
  `python -m stages.<name>` entries.
ISSUE_EOF
)
new_issue "Task: CLI orchestrator, stage runner, per-language isolation, test-video generator" "$BODY"

# ---------------------------------------------------------------- Task 2
BODY=$(cat <<'ISSUE_EOF'
## Objective

Implement pipeline stages 1-2: ffmpeg audio extraction and whisper-1
transcription with timestamps, assembling the source-language SRT ourselves.

## Context & references

- Epic: none (hackathon flat mode)
- Requirements: REQ-004 (docs/agreements/requirements.md)
- Decisions: docs/agreements/adr-0001-pipeline.md stages 1-2 — whisper-1
  `verbose_json` chosen over gpt-4o-transcribe (contradictory timestamp
  docs); the API returns one response format per request, so SRT is built
  from segments (a direct `srt`-format call is only a fallback). Stage
  contract: .github/copilot-instructions.md

## Acceptance criteria

- [ ] `stages/extract.py`: video in → `work/audio.mp3` (16 kHz mono); the
      full ffmpeg command line is logged before execution.
- [ ] `stages/transcribe.py`: real whisper-1 call with
      `response_format=verbose_json`; segments `{id, start, end, text}`
      persisted to `work/segments.json` (UTF-8, Japanese text survives).
- [ ] `common/srt.py`: builds a valid SRT from segments (index,
      `HH:MM:SS,mmm --> HH:MM:SS,mmm`, blank-line separators, lines wrapped
      at 42 chars) → `work/source.srt`; also parses SRT back for tests.
- [ ] Both stage modules run standalone via `python -m stages.<name>` with
      args documented in the module docstring.

## Out of scope

- Translation, TTS, muxing.
- Chunking for inputs whose audio exceeds whisper-1's 25 MB cap.

## File ownership

- stages/extract.py
- stages/transcribe.py
- common/srt.py

## Verification

While assets/sample.mp4 is not yet committed, verify with real APIs against a
self-made test video (ffmpeg color bars + gpt-4o-mini-tts narration). If
`scripts/make_test_video.py` is not on main yet, create the clip inline:
synthesize about 20 s of Japanese narration with gpt-4o-mini-tts and mux it
over `testsrc2=size=1280x720:rate=30` color bars.

```bash
python scripts/make_test_video.py || echo "generate testclip inline (see above)"
python -m stages.extract assets/testclip.mp4 work/
python -m stages.transcribe work/audio.mp3 work/      # real whisper-1 call
python - <<'PY'
import json
segs = json.load(open("work/segments.json"))
assert segs and all(s["end"] > s["start"] for s in segs)
print(len(segs), "segments ok")
PY
ffmpeg -v error -i work/source.srt -f null - && echo "SRT parses"
```

## Routing

- Surface: exec:cloud
- Suggested role: default
- Model/reasoning tier: standard
- Parallel-safe: yes — ownership disjoint from all other tasks

## Handoff notes

- `work/segments.json` schema `{id, start, end, text}` is the input contract
  for the translation task; `common/srt.py` is imported (not modified) by it.
ISSUE_EOF
)
new_issue "Task: Stages 1-2 — audio extraction + whisper-1 transcription + SRT assembly" "$BODY"

# ---------------------------------------------------------------- Task 3
BODY=$(cat <<'ISSUE_EOF'
## Objective

Implement pipeline stage 3: translate the whole segment array in one chat
call per target language (Structured Outputs), with tone and length
constraints, per-segment emotion tags, and per-language SRT output.

## Context & references

- Epic: none (hackathon flat mode)
- Requirements: REQ-004; emits the emotion tags used by REQ-101
  (docs/agreements/requirements.md)
- Decisions: docs/agreements/adr-0001-pipeline.md stage 3 — one batched call
  beats per-segment calls on terminology/pronoun consistency and latency.
  Stage contract: .github/copilot-instructions.md

## Acceptance criteria

- [ ] `stages/translate.py`: `work/segments.json` + target language → real
      chat call with Structured Outputs (JSON schema: array of
      `{id, text, emotion}`) → `work/{lang}/segments.json`.
- [ ] Prompt constraints encoded: keep speaker tone; subtitle lines ≤ 42
      chars; translation speakable within the source segment duration;
      `emotion` from the fixed enum
      `neutral | whisper | excited | calm | serious`.
- [ ] Segment count and ids preserved 1:1; on mismatch retry once with the
      validation error appended, then fail that language only (feeds
      REQ-008 isolation in the orchestrator).
- [ ] Per-language SRT written via `common/srt.py` to
      `work/{lang}/{lang}.srt`.
- [ ] Standalone run via `python -m stages.translate` documented.

## Out of scope

- TTS synthesis; SRT builder internals (owned by the stages 1-2 task);
  prompt tuning beyond the constraints above.

## File ownership

- stages/translate.py

## Verification

While assets/sample.mp4 is not yet committed, verify with real APIs against a
self-made test video (ffmpeg color bars + gpt-4o-mini-tts narration); derive
`work/segments.json` from it via stages 1-2, or hand-write a 5-segment
Japanese fixture matching the schema if stages 1-2 are not merged yet.

```bash
python -m stages.translate work/segments.json en work/en/   # real chat call
python - <<'PY'
import json
src = json.load(open("work/segments.json"))
out = json.load(open("work/en/segments.json"))
assert [s["id"] for s in src] == [s["id"] for s in out]
enum = {"neutral", "whisper", "excited", "calm", "serious"}
assert all(s["emotion"] in enum for s in out)
print("ids and emotions ok")
PY
ffmpeg -v error -i work/en/en.srt -f null - && echo "SRT parses"
```

## Routing

- Surface: exec:cloud
- Suggested role: default
- Model/reasoning tier: standard
- Parallel-safe: yes — ownership disjoint from all other tasks

## Handoff notes

- `work/{lang}/segments.json` (`{id, text, emotion}`) is the input contract
  for the TTS task.
ISSUE_EOF
)
new_issue "Task: Stage 3 — batch translation with emotion tags + per-language SRT" "$BODY"

# ---------------------------------------------------------------- Task 4
BODY=$(cat <<'ISSUE_EOF'
## Objective

Implement pipeline stages 4-5: per-segment TTS through a swappable
Synthesizer adapter (concurrency 5), then fit each clip to its source slot
with atempo and assemble the dub track on the source timeline.

## Context & references

- Epic: none (hackathon flat mode)
- Requirements: REQ-007, REQ-011 (docs/agreements/requirements.md)
- Decisions: docs/agreements/adr-0001-pipeline.md stages 4-5 and "TTS
  replaceability" — gpt-4o-mini-tts `speed` is unreliable, so duration
  correction happens entirely in ffmpeg; atempo clamped 0.75-1.4; remainder
  silence-padded; placement via adelay+amix. Stage contract:
  .github/copilot-instructions.md

## Acceptance criteria

- [ ] `common/synth.py`: `Synthesizer` protocol
      (`synthesize(text, voice, style_instructions, out_path)`) +
      `OpenAISynthesizer` (gpt-4o-mini-tts); `asyncio.Semaphore(5)` and
      exponential backoff on 429 live in the calling layer (REQ-011) so an
      ElevenLabs adapter can drop in unchanged.
- [ ] `stages/tts.py`: `work/{lang}/segments.json` → per-segment audio
      `work/{lang}/seg_{id}.mp3`; the emotion tag is mapped into the TTS
      `instructions` text.
- [ ] `stages/timing.py`: ffprobe each clip → atempo ratio clamped to
      0.75-1.4 → silence pad → place at the source start time via
      adelay/amix → `work/{lang}/dub_raw.m4a`; drift logged per segment plus
      the mean; mean ≤ 0.5 s on the test clip (REQ-007).
- [ ] Both stage modules run standalone via `python -m stages.<name>`.

## Out of scope

- Original-audio bed and final mux (stages 6-7 task); translation.

## File ownership

- stages/tts.py
- stages/timing.py
- common/synth.py

## Verification

While assets/sample.mp4 is not yet committed, verify with real APIs against a
self-made test video (ffmpeg color bars + gpt-4o-mini-tts narration); use the
`work/{lang}/segments.json` produced by stage 3, or a hand-written 5-segment
English fixture matching `{id, text, emotion}` if stage 3 is not merged yet.

```bash
python -m stages.tts work/en/segments.json work/en/        # real TTS calls, max 5 in flight
python -m stages.timing work/en/ work/segments.json
# expected: drift table printed per segment + "mean drift: X.XXXs" with X <= 0.5
ffprobe -v error -show_entries format=duration work/en/dub_raw.m4a
# expected: duration == source duration within 0.1 s
```

## Routing

- Surface: exec:cloud
- Suggested role: default
- Model/reasoning tier: standard
- Parallel-safe: yes — ownership disjoint from all other tasks

## Handoff notes

- `work/{lang}/dub_raw.m4a` is the input contract for the mixdown task.
- Voice choice per language is a constructor arg; demo voices get picked by
  the human later — do not hardcode beyond a sensible default.
ISSUE_EOF
)
new_issue "Task: Stages 4-5 — segment TTS via Synthesizer adapter (semaphore 5) + atempo timing fit" "$BODY"

# ---------------------------------------------------------------- Task 5
BODY=$(cat <<'ISSUE_EOF'
## Objective

Implement pipeline stages 6-7: bed the original audio under the dub
(amix normalize=0), then produce all four per-language deliverables:
final_{lang}.mp4, burned_{lang}.mp4, {lang}.srt, dub_{lang}.m4a.

## Context & references

- Epic: none (hackathon flat mode)
- Requirements: REQ-002, REQ-003 (burned-in is mandatory — Instagram Reels
  and TikTok accept no SRT sidecar), REQ-005, REQ-009
  (docs/agreements/requirements.md)
- Decisions: docs/agreements/adr-0001-pipeline.md stages 6-7 and degradation
  order (burned-in and timing fit are never cut). Stage contract:
  .github/copilot-instructions.md

## Acceptance criteria

- [ ] `stages/mixdown.py`: `work/{lang}/dub_raw.m4a` + original audio at
      `volume=0.15` mixed with `amix=inputs=2:normalize=0`; the exact filter
      string appears in the stage log (REQ-009 evidence).
- [ ] `stages/mux.py` produces under `out/`:
      `final_{lang}.mp4` (`-map 0:v -map 1:a -c:v copy -c:a aac` + `mov_text`
      soft subtitles + language metadata), `dub_{lang}.m4a` (audio only,
      source duration), `{lang}.srt` (copied from `work/{lang}/`).
- [ ] `out/burned_{lang}.mp4` rendered via the `subtitles` filter with
      `force_style` naming a Noto CJK font; ja/ko glyphs render (no tofu).
- [ ] ffprobe assertions pass for all four deliverables.
- [ ] Both stage modules run standalone via `python -m stages.<name>`.

## Out of scope

- 9:16 vertical export (stretch task); timing fit; translation.

## File ownership

- stages/mixdown.py
- stages/mux.py

## Verification

While assets/sample.mp4 is not yet committed, verify with real APIs against a
self-made test video (ffmpeg color bars + gpt-4o-mini-tts narration). If the
stages 4-5 task is not merged yet, fabricate `work/en/dub_raw.m4a` with a
direct gpt-4o-mini-tts call (real API) padded to the clip duration.

```bash
python -m stages.mixdown assets/testclip.mp4 work/en/
grep "normalize=0" work/en/*.log && echo "REQ-009 evidence ok"
python -m stages.mux assets/testclip.mp4 work/en/ out/ en
ffprobe -v error -show_entries stream=codec_type,codec_name out/final_en.mp4
# expected: video codec identical to input (stream copy), aac audio, mov_text subtitles
ffprobe -v error -show_entries stream=codec_type out/dub_en.m4a   # audio only
ffmpeg -y -ss 3 -i out/burned_en.mp4 -frames:v 1 frame.png        # subtitles visible in frame
```

## Routing

- Surface: exec:cloud
- Suggested role: default
- Model/reasoning tier: standard
- Parallel-safe: yes — ownership disjoint from all other tasks

## Handoff notes

- `out/burned_{lang}.mp4` is the input for the stretch vertical-export task.
ISSUE_EOF
)
new_issue "Task: Stages 6-7 — mixdown (amix normalize=0), mux, soft + burned subtitles, m4a export" "$BODY"

# ---------------------------------------------------------------- Task 6 (stretch)
BODY=$(cat <<'ISSUE_EOF'
## Objective

Stretch: add 9:16 vertical exports with burned-in subtitles for Reels/TikTok,
and the emotion-direction A/B demo asset.

## Context & references

- Epic: none (hackathon flat mode)
- Requirements: REQ-101, REQ-102 (docs/agreements/requirements.md)
- Decisions: docs/agreements/adr-0001-pipeline.md — vertical export is
  additive and must never block the core pipeline. Start only after the MVP
  tasks are merged and the end-to-end run is green.

## Acceptance criteria

- [ ] `stages/vertical.py`: produces `out/vertical_{lang}.mp4` at 1080x1920
      from the pipeline outputs (default: center crop; optional
      `--blur-pad` variant is a bonus), subtitles burned in and placed
      inside the vertical safe area.
- [ ] `scripts/emotion_ab.py`: renders one segment twice through
      `common/synth.py` — neutral instructions vs emotion-directed —
      writing `demo/emotion_flat.mp3` and `demo/emotion_directed.mp3`
      (REQ-101 A/B evidence).
- [ ] Standalone runs documented in both module docstrings.

## Out of scope

- Any change to core stages 1-7, `dub.py`, or `common/` modules other than
  importing them; speaker diarization (REQ-103 stays unassigned today).

## File ownership

- stages/vertical.py
- scripts/emotion_ab.py
- demo/

## Verification

While assets/sample.mp4 is not yet committed, verify with real APIs against a
self-made test video (ffmpeg color bars + gpt-4o-mini-tts narration) and the
`out/burned_en.mp4` produced from it by stages 6-7.

```bash
python -m stages.vertical out/burned_en.mp4 out/vertical_en.mp4
ffprobe -v error -show_entries stream=width,height out/vertical_en.mp4
# expected: 1080x1920
ffmpeg -y -ss 3 -i out/vertical_en.mp4 -frames:v 1 vframe.png     # subtitles visible
python scripts/emotion_ab.py                                       # real TTS calls
ls demo/emotion_flat.mp3 demo/emotion_directed.mp3
```

## Routing

- Surface: exec:cloud
- Suggested role: default
- Model/reasoning tier: standard
- Parallel-safe: yes — ownership disjoint; but schedule after MVP tasks
  merge (depends on their outputs at runtime, not on their files)

## Handoff notes

- The A/B pair feeds the demo's "direction under your control" beat; tell
  the human where the files land.
ISSUE_EOF
)
new_issue "Task (stretch): Stage 8 — 9:16 vertical exports + emotion A/B demo asset" "$BODY"

echo "Done. 6 Task issues filed."

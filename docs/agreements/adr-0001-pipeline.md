# ADR-0001: Seven-stage dubbing pipeline on OpenAI APIs plus ffmpeg

- **Status:** accepted
- **Date:** 2026-07-18
- **Supersedes:** none

## Context

FUKIKAERU converts one local video into per-language dubbed deliverables the
creator fully owns (REQ-001..011). The pitch is multi-platform: YouTube
auto-dubbing has been open to all creators since February 2026, so the value
is not access — it is control (voice, wording, emotion direction),
portability (files in hand, usable on Instagram Reels, TikTok, X, own
sites), and feeding YouTube's multi-language audio tracks with a
high-quality self-made dub. Reels and TikTok accept no SRT sidecar, which
promotes the burned-in subtitle render from nice-to-have to a mandatory
deliverable (REQ-003).

Constraints: a 3-hour hackathon, implementation delegated to a cloud coding
agent, verification against real APIs only, every component pre-verified
before today.

## Decision

Seven stages, each an isolated module under `stages/` with all intermediates
persisted to `work/` (source-level) and `work/{lang}/` (per-language), so any
stage can be rerun via `--from-stage` (REQ-010). Stages 1-2 run once per
input; stages 3-7 fan out per target language with failure isolation
(REQ-008).

| # | Stage | Tool | Why this choice |
|---|---|---|---|
| 1 | extract | `ffmpeg -vn -ac 1 -ar 16000` to mp3 | 16 kHz mono mp3 keeps a 90 s clip far under whisper-1's 25 MB cap; no re-encode of video ever happens here |
| 2 | transcribe | `whisper-1`, `response_format=verbose_json` | One call returns segments with timestamps; SRT is assembled by our own code because the API returns one format per request (a direct `srt` call is kept only as a fallback). `gpt-4o-transcribe` timestamp support has contradictory documentation — whisper-1 is the boring, safe first choice for demo day |
| 3 | translate | One chat completion per language, Structured Outputs, whole segment array in one call | Batch translation beats per-segment calls on terminology and pronoun consistency and on latency. The schema-constrained JSON output survives round-trips; prompt constraints: keep speaker tone, subtitle lines ≤ 42 chars, translation speakable within the source segment duration, and a per-segment emotion tag for stage 4 |
| 4 | tts | `gpt-4o-mini-tts` per segment, `asyncio.Semaphore(5)` | `instructions` accepts natural-language style direction (emotion tags land here) — the "directable dub" differentiator. The `speed` parameter is unreliable, so duration correction is deferred entirely to ffmpeg. Concurrency cap plus exponential backoff prevents 429 storms (REQ-011) |
| 5 | timing | `ffprobe` measure, `atempo` clamped 0.75-1.4, silence pad, `adelay`+`amix` placement | Fitting each clip to its source slot keeps lips-and-voice desync below the "looks broken" threshold; the clamp keeps speech natural; residual drift is logged per segment and the mean must stay ≤ 0.5 s (REQ-007) |
| 6 | mixdown | original audio at `volume=0.15` under the dub, `amix=inputs=2:normalize=0` | Five minutes of work for a large perceived-quality jump (BGM and room tone survive). `normalize=0` is load-bearing: default amix normalization ducks the dub itself (REQ-009) |
| 7 | deliver | mux `-c:v copy` + AAC dub + `mov_text` soft subs; SRT; `dub_{lang}.m4a`; burned-in render | Stream-copying video is fast and lossless. Four deliverables per language cover every platform: `final_{lang}.mp4` (anywhere), `burned_{lang}.mp4` (Reels/TikTok, subtitles via the `subtitles` filter with a Noto CJK font — the only re-encode in the pipeline), `{lang}.srt`, `dub_{lang}.m4a` (YouTube multi-language audio track) |

The orchestrator (`dub.py`) owns per-language fan-out, failure isolation, the
end-of-run status summary, and `--from-stage`. Stage contract (module
signature, standalone smoke entry, no `__init__.py` — namespace packages) is
specified in `.github/copilot-instructions.md`.

## Degradation order under time pressure

1. Drop the second language: ship `en` only, but keep the multi-language
   `--to` interface intact.
2. Drop the background bed (stage 6 ducking mix).
3. Never drop: **timing fit (stage 5)** — desync reads as "broken", it is the
   quality floor — and **burned-in subtitles (REQ-003)** — they carry the
   multi-platform story (Reels/TikTok accept no SRT sidecar).

The 9:16 vertical export stays a stretch stage (additive `stages/vertical.py`;
it can never block the core pipeline).

## TTS replaceability

Stage 4 calls synthesis only through a `Synthesizer` protocol
(`common/synth.py`): `synthesize(text, voice, style_instructions, out_path)`.
`OpenAISynthesizer` (gpt-4o-mini-tts) is the default; an
`ElevenLabsSynthesizer` can drop in for creators who want voice cloning
(about 30 languages) without touching stages 5-7. Concurrency limits and
backoff live in the caller, not the adapter, so they apply to any backend.

## Consequences

- Easier: parallel implementation (one task per stage group with disjoint
  file ownership), cheap retries (`--from-stage` plus persisted
  intermediates), per-language isolation, and a demo story that maps 1:1 to
  visible files.
- Harder: two ffmpeg invocation styles must stay correct (filter-graph
  quoting for `subtitles=` and `amix`); the burned-in render doubles encode
  work for one output (accepted — it is the only re-encode); whisper-1
  word-level granularity is coarser than newer models (accepted for demo
  reliability).
- Must now be true: ffmpeg/ffprobe and Noto CJK fonts exist in every
  execution environment (`.github/workflows/copilot-setup-steps.yml`), and
  `OPENAI_API_KEY` with internet access is available wherever verification
  runs.

## References

- YouTube auto-dubbing open to all creators (2026-02), Expressive speech: support.google.com/youtube/answer/15569972
- YouTube multi-language audio tracks for all creators (2025-09): support.google.com/youtube/answer/13338784
- OpenAI speech-to-text (`whisper-1` verbose_json/srt, 25 MB cap, diarize): developers.openai.com/api/reference (audio/transcriptions)
- `gpt-4o-mini-tts` voices and `instructions`: platform.openai.com/docs/guides/text-to-speech
- ffmpeg subtitle burn-in, `amix`, `atempo`: trac.ffmpeg.org/wiki/HowToBurnSubtitlesIntoVideo and the ffmpeg filter documentation
- ElevenLabs Dubbing (about 30 languages, BGM retention): elevenlabs.io/docs

# ADR-0001: Seven-stage dubbing pipeline on Azure OpenAI plus ffmpeg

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

The provider contract is defined by ADR-0002: Azure OpenAI v1 with key-based
authentication is the only hackathon path. Microsoft Entra ID is the
recommended production follow-up and is out of scope here. Runtime clients
must fail closed when the required Azure endpoint, key, deployment aliases,
or audio preview version are absent or invalid; they must never fall back to
the public OpenAI endpoint.

## Decision

Seven stages, each an isolated module under `stages/` with all intermediates
persisted to `work/` (source-level) and `work/{lang}/` (per-language), so any
stage can be rerun via `--from-stage` (REQ-010). Stages 1-2 run once per
input; stages 3-7 fan out per target language with failure isolation
(REQ-008).

| # | Stage | Tool | Why this choice |
|---|---|---|---|
| 1 | extract | `ffmpeg -vn -ac 1 -ar 16000` to mp3 | 16 kHz mono mp3 keeps a 90 s clip far under whisper-1's 25 MB cap; no re-encode of video ever happens here |
| 2 | transcribe | Azure Whisper deployment, `response_format=verbose_json` | The `AZURE_OPENAI_TRANSCRIBE_DEPLOYMENT` alias is passed as `model`; one call returns segments with timestamps. SRT is assembled by our own code because the API returns one format per request (a direct `srt` call is kept only as a fallback). |
| 3 | translate | Azure chat deployment, Structured Outputs, whole segment array in one call | The `AZURE_OPENAI_CHAT_DEPLOYMENT` alias is passed as `model`. Batch translation beats per-segment calls on terminology and pronoun consistency and on latency. The schema-constrained JSON output survives round-trips; prompt constraints: keep speaker tone, subtitle lines ≤ 42 chars, translation speakable within the source segment duration, and a per-segment emotion tag for stage 4. |
| 4 | tts | Azure `gpt-4o-mini-tts` deployment per segment, `asyncio.Semaphore(5)` | The `AZURE_OPENAI_TTS_DEPLOYMENT` alias is passed as `model`; `instructions` accepts natural-language style direction (emotion tags land here) — the "directable dub" differentiator. The `speed` parameter is unreliable, so duration correction is deferred entirely to ffmpeg. Concurrency cap plus exponential backoff prevents 429 storms (REQ-011). |
| 5 | timing | `ffprobe` measure, `atempo` clamped 0.75-1.4, silence pad, `adelay`+`amix` placement | Fitting each clip to its source slot keeps lips-and-voice desync below the "looks broken" threshold; the clamp keeps speech natural; residual drift is logged per segment and the mean must stay ≤ 0.5 s (REQ-007) |
| 6 | mixdown | original audio at `volume=0.15` under the dub, `amix=inputs=2:normalize=0` | Five minutes of work for a large perceived-quality jump (BGM and room tone survive). `normalize=0` is load-bearing: default amix normalization ducks the dub itself (REQ-009) |
| 7 | deliver | mux `-c:v copy` + AAC dub + `mov_text` soft subs; SRT; `dub_{lang}.m4a`; burned-in render | Stream-copying video is fast and lossless. Four deliverables per language cover every platform: `final_{lang}.mp4` (anywhere), `burned_{lang}.mp4` (Reels/TikTok, subtitles via the `subtitles` filter with a Noto CJK font — the only re-encode in the pipeline), `{lang}.srt`, `dub_{lang}.m4a` (YouTube multi-language audio track) |

The orchestrator (`dub.py`) owns per-language fan-out, failure isolation, the
end-of-run status summary, and `--from-stage`. Stage contract (module
signature, standalone smoke entry, no `__init__.py` — namespace packages) is
specified in `.github/copilot-instructions.md`.

Chat/Structured Outputs use the GA v1 client rooted at the required
`OPENAI_BASE_URL`. Audio transcription and speech use a separate client for
the Azure preview endpoints, selected with
`AZURE_OPENAI_AUDIO_API_VERSION=preview`. Both use the required
`OPENAI_API_KEY` Azure resource key. Azure deployment aliases are not
necessarily their underlying model IDs; every call uses the corresponding
alias above as its `model` value. See ADR-0002 for the canonical validation,
region, and data residency contract.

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

Stage 4 calls Azure synthesis only through a `Synthesizer` protocol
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
  execution environment (`.github/workflows/copilot-setup-steps.yml`). The
  complete ADR-0002 environment contract — `OPENAI_BASE_URL`,
  `OPENAI_API_KEY`, all three Azure deployment aliases, and
  `AZURE_OPENAI_AUDIO_API_VERSION` — plus internet access is available
  wherever verification runs.

## References

- YouTube auto-dubbing open to all creators (2026-02), Expressive speech: support.google.com/youtube/answer/15569972
- YouTube multi-language audio tracks for all creators (2025-09): support.google.com/youtube/answer/13338784
- OpenAI speech-to-text (`whisper-1` verbose_json/srt, 25 MB cap, diarize): developers.openai.com/api/reference (audio/transcriptions)
- `gpt-4o-mini-tts` voices and `instructions`: platform.openai.com/docs/guides/text-to-speech
- ffmpeg subtitle burn-in, `amix`, `atempo`: trac.ffmpeg.org/wiki/HowToBurnSubtitlesIntoVideo and the ffmpeg filter documentation
- ElevenLabs Dubbing (about 30 languages, BGM retention): elevenlabs.io/docs

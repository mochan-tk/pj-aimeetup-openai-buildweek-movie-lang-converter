# Requirements — FUKIKAERU

One row per verifiable requirement. IDs are permanent: never reuse or
renumber; supersede instead (`Status: superseded by REQ-###`).

Product in one line: `python dub.py input.mp4 --to en,ko` turns one local
video into per-language dubbed deliverables the creator owns as plain files —
for YouTube (multi-language audio tracks), Instagram Reels and TikTok
(burned-in subtitles; those platforms accept no SRT sidecar), X, and any
site. Pitch: "record once, ship to every platform in every language."

Design rationale and degradation order: `docs/agreements/adr-0001-pipeline.md`.

## MVP — must hold for the demo

| ID | Requirement | Source | Verification hint | Status |
|---|---|---|---|---|
| REQ-001 | One command `python dub.py <input.mp4> --to <lang>[,<lang>...]` runs the full pipeline for every requested target language with no further interaction, using only the fail-closed Azure OpenAI contract in ADR-0002 | brief §2 | run on `assets/sample.mp4` with the required Azure endpoint, key, deployment aliases, and audio preview version; observe real Azure calls and per-language outputs under `out/`; missing or non-Azure `OPENAI_BASE_URL` must fail before any request | agreed |
| REQ-002 | Per language: `out/final_{lang}.mp4` — original video stream copied (`-c:v copy`), dubbed AAC audio, `mov_text` soft subtitles with language metadata | brief §2 | `ffprobe` shows unchanged video codec, `aac` audio, `mov_text` subtitle stream; subtitles display in QuickTime | agreed |
| REQ-003 | Per language: `out/burned_{lang}.mp4` — subtitles burned into pixels. Mandatory deliverable (Instagram Reels and TikTok accept no SRT sidecar); it is never cut for time | design update 2026-07-18 | extract a frame at a subtitled timestamp; glyphs render (Noto CJK for ja/ko, no tofu) | agreed |
| REQ-004 | Per language: `out/{lang}.srt` — valid SRT (source SRT assembled from Azure Whisper `verbose_json` segments; target SRTs from translated segments) | brief §3-2 | make a real Azure transcription call with `AZURE_OPENAI_TRANSCRIBE_DEPLOYMENT`, then verify `ffmpeg -v error -i out/en.srt -f null -` parses and the file opens in a player | agreed |
| REQ-005 | Per language: `out/dub_{lang}.m4a` — audio-only AAC track suitable for YouTube multi-language audio upload, same duration as the source | brief §2 | `ffprobe`: one audio stream, no video, duration matches source ±0.1 s | agreed |
| REQ-006 | A 90 s input with two target languages completes in ≤ 10 min wall clock; elapsed time is logged (the demo shows the log, never a live run) | brief §5 | `time python dub.py assets/sample.mp4 --to en,ko` | agreed |
| REQ-007 | Sync quality: per-segment placement error vs source timestamps is logged as a drift table; mean absolute error ≤ 0.5 s | brief §5 | stage 5 prints the drift table and its mean at completion | agreed |
| REQ-008 | Per-language isolation: a failure in one target language never blocks the others; the run ends with a per-language status summary and a nonzero exit only when all languages fail | brief §8-1 | run `--to en,xx` (bogus code): `en` deliverables still produced, summary shows `xx: failed` | agreed |
| REQ-009 | Background bed: original audio under the dub at `volume=0.15`, mixed with `amix=inputs=2:normalize=0` (default amix normalization would duck the dub itself) | brief §3-6 | listen for the bed; grep the stage log for `normalize=0` | agreed |
| REQ-010 | Resumability: `--from-stage <n>` restarts from any stage using intermediates persisted under `work/` and `work/{lang}/` | brief §8-1 | rerun with `--from-stage 5`; completes without new whisper/translation calls | agreed |
| REQ-011 | Azure TTS concurrency capped at 5 (`asyncio.Semaphore(5)`) with exponential backoff on HTTP 429 | brief §7 | real Azure speech calls use `AZURE_OPENAI_TTS_DEPLOYMENT` and `AZURE_OPENAI_AUDIO_API_VERSION=preview`; code inspection and the stage log show at most 5 requests in flight | agreed |

## Stretch — only after every MVP row holds

| ID | Requirement | Source | Verification hint | Status |
|---|---|---|---|---|
| REQ-101 | Emotion-directed TTS: translation emits a per-segment emotion tag (`neutral`, `whisper`, `excited`, `calm`, `serious`) that is passed into the Azure `gpt-4o-mini-tts` deployment's `instructions`; an A/B demo asset (flat vs directed) exists | brief §3 stretch 1 | make real Azure speech calls with `AZURE_OPENAI_TTS_DEPLOYMENT`; listen to the A/B pair produced by `scripts/emotion_ab.py` | agreed (stretch) |
| REQ-102 | 9:16 vertical export `out/vertical_{lang}.mp4` (1080x1920, subtitles burned in, inside the vertical safe area) for Reels/TikTok | design update 2026-07-18 | `ffprobe` reports 1080x1920; extracted frame shows subtitles | agreed (stretch) |
| REQ-103 | Per-speaker voices via `gpt-4o-transcribe-diarize` (up to 4 registered speakers), each mapped to a distinct TTS voice | brief §3 stretch 2 | two-speaker clip yields two distinct voices in the dub | agreed (stretch) |

## Non-goals (hackathon)

- Web UI (CLI plus the generated file list is enough).
- Uploading to YouTube or any platform.
- Voice cloning — acknowledged by design instead: the Azure TTS layer is a
  swappable adapter so ElevenLabs can replace OpenAI TTS
  (`docs/agreements/adr-0001-pipeline.md`, "TTS replaceability").
- Inputs whose extracted audio exceeds whisper-1's 25 MB cap (no chunking
  today; a 90 s demo clip is far below it).

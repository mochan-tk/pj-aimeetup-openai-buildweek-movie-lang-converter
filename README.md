# FUKIKAERU

FUKIKAERU turns one local video into dubbed files for YouTube, Instagram
Reels, TikTok, X, and other platforms. You provide the video and your own
OpenAI API key; the output remains a set of ordinary local files.

## Quickstart

Requirements: Python 3.11 or newer, `ffmpeg`, `ffprobe`, and an OpenAI API
key.

```bash
python3 -m pip install -r requirements.txt
export OPENAI_API_KEY=your_key_here
python dub.py input.mp4 --to en,ko
```

The seven-stage pipeline runs extraction and transcription once, then fans
translation, speech generation, timing, mixdown, and delivery out by target
language. Intermediate files are persisted under `work/`. Resume at a stage
without repeating earlier API calls with, for example:

```bash
python dub.py input.mp4 --to en,ko --from-stage 5
```

Each successful language produces these files under `out/`:

- `final_{lang}.mp4`: copied source video with dubbed AAC audio and soft subtitles
- `burned_{lang}.mp4`: video with subtitles burned into the image
- `{lang}.srt`: translated subtitles
- `dub_{lang}.m4a`: audio-only AAC dub

A 90-second source with two languages is designed to complete within roughly
10 minutes. Actual runtime depends on API and encoding speed.

## Synthetic verification clip

Until `assets/sample.mp4` is available, create a 20-second 1280x720 test clip.
This makes a real `gpt-4o-mini-tts` API call for Japanese narration and needs
`OPENAI_API_KEY`:

```bash
python scripts/make_test_video.py
python dub.py assets/testclip.mp4 --to en
```

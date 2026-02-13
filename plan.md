# Unified Podcast Shorts Processing Pipeline

## Context

You have multiple short podcast videos and need a streamlined, one-command workflow to:
1. Transcribe audio to English subtitles
2. Translate to Chinese subtitles
3. Generate social media titles and descriptions
4. Burn styled subtitles into two versions of each video (EN + ZH)

Currently this requires running 3 separate scripts. This plan consolidates everything into a single `process.py` script in the `Shorts-subtitle/` directory.

---

## What We're Building

A single Python script: **`process.py`**

Usage:
```bash
python3 process.py --input ./videos --output ./output
```

Drop MP4 files into the input folder, run the command, and get everything in the output folder.

---

## Output Structure (per video)

```
output/
  video_name/
    video_name_en.srt           # English subtitles (ALL CAPS)
    video_name_zh.srt           # Chinese subtitles
    video_name_transcript.txt   # Full transcript
    video_name_metadata.json    # Titles + descriptions for social media
    video_name_EN.mp4           # Video with English subtitles burned in
    video_name_ZH.mp4           # Video with Chinese subtitles burned in
  summary.md                    # Aggregated titles/descriptions for all videos
```

---

## Processing Pipeline (7 steps per video)

| Step | Action | Tool |
|------|--------|------|
| 1 | Extract audio (16kHz mono WAV) | ffmpeg |
| 2 | Transcribe audio | Whisper `small` model |
| 3 | Generate English SRT (ALL CAPS) | Python |
| 4 | Translate to Chinese SRT | Claude API (batch) |
| 5 | Generate titles + descriptions | Claude API |
| 6 | Burn English subtitles into video | ffmpeg |
| 7 | Burn Chinese subtitles into video | ffmpeg |

---

## Subtitle Style (matching your screenshot)

Bold white ALL CAPS text with thick black outline and shadow — no background box:

| Parameter | Value | Notes |
|-----------|-------|-------|
| BorderStyle | 1 | Outline + shadow (NOT 4 = background box) |
| Bold | 1 | Bold weight |
| PrimaryColour | `&H00FFFFFF` | White text |
| OutlineColour | `&H00000000` | Black outline |
| Outline | 3 | Thick outline for readability on small screens |
| Shadow | 2 | Drop shadow for depth |
| Alignment | 2 | Bottom center |
| MarginV | 60 | Distance from bottom edge |
| Font (EN) | Futura, size 28 | Clean bold sans-serif, available on macOS |
| Font (ZH) | Heiti SC, size 32 | Simplified Chinese sans-serif, available on macOS |
| Text case | UPPERCASE | Applied in Python when writing English SRT |

---

## CLI Options

```
--input, -i      Input directory with MP4 files (default: current dir)
--output, -o     Output directory (default: ./output)
--whisper-model  Whisper model: tiny/base/small/medium/large (default: small)
--skip-translation  Skip Chinese translation (no API needed)
--skip-titles       Skip title/description generation
--skip-burn         Only generate SRT/transcript, no video output
--font-en        English font (default: Futura)
--font-zh        Chinese font (default: Heiti SC)
--verbose, -v    Show detailed ffmpeg output
```

---

## Key Design Decisions

1. **Single file** (~400 lines) — consistent with existing project style, easy to run/share
2. **Batch translation** — all subtitle segments sent to Claude in one API call instead of per-segment (faster, cheaper, more consistent)
3. **Sequential processing** — videos processed one at a time to avoid memory issues with Whisper
4. **Sanitized output names** — special characters in filenames replaced with underscores for safe filesystem/ffmpeg usage
5. **Graceful degradation** — if Claude API is unavailable, transcription and subtitle burning still work (English SRT copied as Chinese placeholder)
6. **Claude API** for both translation and title generation (using `claude-3-haiku-20240307` — fast and cheap, configurable)

---

## Implementation Steps

### Step 1: Create `process.py` with imports, constants, and CLI argument parsing
- Define subtitle style constants (EN and ZH)
- Set up argparse with all options
- Include startup checks for whisper, anthropic, ffmpeg

### Step 2: Implement utility functions
- `sanitize_filename()` — clean special characters from names
- `format_timestamp()` — seconds to SRT timestamp format
- `parse_srt()` / `write_srt()` — SRT file I/O
- Reuse patterns from existing `process_videos.py` and `fix_and_translate.py`

### Step 3: Implement core pipeline functions
- `extract_audio()` — ffmpeg audio extraction
- `transcribe_audio()` — Whisper transcription
- `create_english_srt()` — SRT generation with UPPERCASE text
- `translate_srt()` — batch Claude API translation
- `generate_metadata()` — Claude API title/description generation
- `burn_subtitles()` — ffmpeg subtitle burning with outline style

### Step 4: Implement orchestration
- `process_single_video()` — runs all 7 steps for one video
- `main()` — discovers videos, loads models, processes all videos
- `print_summary()` — writes summary.md and prints results

### Step 5: Test end-to-end
- Run with one of the existing test videos
- Verify subtitle style matches the screenshot
- Verify Chinese translation quality
- Verify metadata JSON output

---

## Files to Reference (existing patterns to reuse)

| File | What to reuse |
|------|--------------|
| `Shorts for podcast/process_videos.py` | Audio extraction, Whisper transcription, SRT generation, timestamp formatting |
| `Shorts for podcast/fix_and_translate.py` | SRT parsing regex, Claude API translation pattern |
| `Shorts for podcast/burn_with_style.py` | ffmpeg ASS force_style parameter construction |
| `Shorts for podcast/burn_subs_fixed.py` | Special character handling, temp file approach |

---

## Dependencies

Already available: `ffmpeg`, `python3`, `whisper` (openai-whisper)
May need: `pip3 install anthropic` (for Claude API)

---

## Verification

1. Place a test MP4 in an input folder
2. Run `python3 process.py --input ./test_videos --output ./test_output`
3. Check that all 7 output files are generated per video
4. Visually verify subtitle style on the `_EN.mp4` output matches the screenshot (white bold text, thick black outline, bottom-centered, ALL CAPS)
5. Verify Chinese subtitles are properly translated and readable
6. Check `summary.md` contains usable social media titles and descriptions

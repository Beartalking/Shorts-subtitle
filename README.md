# Shorts Subtitle Pipeline

A single-command tool that turns raw podcast interview clips into social media-ready short videos with bilingual subtitles (English + Chinese), titles, and descriptions.

Built with Python, FFmpeg, OpenAI Whisper, and Claude API.

## What It Does

Drop your video files into a folder, run one command, and get:

- **English subtitles** (ALL CAPS, burned into video)
- **Chinese subtitles** (translated, burned into video)
- **SRT files** for both languages
- **Full transcript**
- **Social media metadata** — titles and descriptions for YouTube Shorts, Instagram, LinkedIn, Twitter, and WeChat

## Quick Start

```bash
# Basic usage
python3 process.py -i ./videos -o ./output

# Skip API features (no ANTHROPIC_API_KEY needed)
python3 process.py -i ./videos -o ./output --skip-translation --skip-titles

# Only generate SRT files, no video burning
python3 process.py -i ./videos -o ./output --skip-burn
```

## Pipeline (7 steps per video)

| Step | What | Tool |
|------|------|------|
| 1 | Extract audio (16kHz mono WAV) | FFmpeg |
| 2 | Transcribe audio | Whisper (medium) |
| 3 | Generate English SRT (ALL CAPS) | Python |
| 4 | Translate to Chinese SRT | Claude API |
| 5 | Generate titles + descriptions | Claude API |
| 6 | Burn English subtitles into video | FFmpeg |
| 7 | Burn Chinese subtitles into video | FFmpeg |

## Output Structure

```
output/
  video_name/
    video_name_en.srt           # English subtitles
    video_name_zh.srt           # Chinese subtitles
    video_name_transcript.txt   # Full transcript
    video_name_metadata.json    # Titles + descriptions
    video_name_EN.mp4           # Video with English subtitles
    video_name_ZH.mp4           # Video with Chinese subtitles
  summary.md                    # All titles/descriptions in one place
```

## Subtitle Style

Bold white text with black outline, bottom-centered. Auto-detects video orientation and adjusts:

### Portrait (vertical video)
- EN: Futura 12pt, Spacing -1, Outline 1, Shadow 1
- ZH: Noto Sans SC Black 14pt, Outline 1, Shadow 1

### Landscape (horizontal video)
- EN: Futura 16pt, Spacing 0, Outline 2, Shadow 1
- ZH: Noto Sans SC Black 18pt, Outline 2, Shadow 1

## CLI Options

```
--input, -i          Input directory with video files (default: current dir)
--output, -o         Output directory (default: ./output)
--whisper-model      tiny/base/small/medium/large (default: medium)
--skip-translation   Skip Chinese translation
--skip-titles        Skip title/description generation
--skip-burn          Only generate SRT/transcript, no video output
--font-en            English font (default: Futura)
--font-zh            Chinese font (default: Noto Sans SC Black)
--landscape          Force landscape style (auto-detected if not set)
--verbose, -v        Show detailed FFmpeg output
```

## Dependencies

- **Python 3.9+**
- **FFmpeg** — `brew install ffmpeg`
- **OpenAI Whisper** — `pip3 install openai-whisper`
- **Anthropic SDK** (optional) — `pip3 install anthropic`

Set `ANTHROPIC_API_KEY` environment variable for translation and title generation. Without it, the pipeline still works for transcription and subtitle burning.

## Supported Formats

- Input: `.mp4`, `.mov`
- Orientation: portrait and landscape (auto-detected)
- Special characters in filenames are handled automatically

## Social Media Metadata Format

Titles: 2 English + 2 Chinese options per video

Descriptions:
- English: YouTube Shorts, Instagram (casual), LinkedIn (professional)
- Chinese: single version for Twitter + WeChat

## License

MIT

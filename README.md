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

Bold yellow text on a solid dark grey background box, bottom-centered. Each subtitle is forced to a single line — long Whisper segments are split at word/punctuation boundaries with timing allocated proportionally.

- Background: `#1C1C1E` (dark grey)
- Text: `#F8D74A` (yellow)
- BorderStyle: 4 (opaque box, no character outline halo — `OutlineColour` is set equal to `BackColour`)

### Portrait (vertical video)
- EN: Futura 12pt, max 22 chars per line
- ZH: Noto Sans SC Black 14pt, max 12 chars per line

### Landscape (horizontal video)
- EN: Futura 16pt, max 40 chars per line
- ZH: Noto Sans SC Black 18pt, max 20 chars per line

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

---

# Shorts 字幕处理流水线

一个一键工具，将原始播客访谈片段转化为可直接发布的社交媒体短视频，包含双语字幕（英文 + 中文）、标题和介绍文字。

基于 Python、FFmpeg、OpenAI Whisper 和 Claude API 构建。

## 功能

把视频文件丢进一个文件夹，运行一个命令，即可获得：

- **英文字幕**（全大写，烧录到视频中）
- **中文字幕**（翻译后烧录到视频中）
- **SRT 字幕文件**（中英文各一份）
- **完整文字稿**
- **社交媒体元数据** — 针对 YouTube Shorts、Instagram、LinkedIn、Twitter 和微信的标题及介绍

## 快速开始

```bash
# 基本用法
python3 process.py -i ./videos -o ./output

# 跳过 API 功能（不需要 ANTHROPIC_API_KEY）
python3 process.py -i ./videos -o ./output --skip-translation --skip-titles

# 仅生成 SRT 文件，不烧录视频
python3 process.py -i ./videos -o ./output --skip-burn
```

## 处理流水线（每个视频 7 步）

| 步骤 | 内容 | 工具 |
|------|------|------|
| 1 | 提取音频（16kHz 单声道 WAV） | FFmpeg |
| 2 | 语音转文字 | Whisper (medium) |
| 3 | 生成英文 SRT（全大写） | Python |
| 4 | 翻译为中文 SRT | Claude API |
| 5 | 生成标题 + 介绍文字 | Claude API |
| 6 | 将英文字幕烧录到视频 | FFmpeg |
| 7 | 将中文字幕烧录到视频 | FFmpeg |

## 输出结构

```
output/
  video_name/
    video_name_en.srt           # 英文字幕
    video_name_zh.srt           # 中文字幕
    video_name_transcript.txt   # 完整文字稿
    video_name_metadata.json    # 标题 + 介绍文字
    video_name_EN.mp4           # 带英文字幕的视频
    video_name_ZH.mp4           # 带中文字幕的视频
  summary.md                    # 所有标题/介绍的汇总文件
```

## 字幕样式

白色粗体文字，黑色描边，底部居中。自动检测视频方向并调整样式：

### 竖屏（纵向视频）
- 英文：Futura 12pt，字间距 -1，描边 1，阴影 1
- 中文：Noto Sans SC Black 14pt，描边 1，阴影 1

### 横屏（横向视频）
- 英文：Futura 16pt，字间距 0，描边 2，阴影 1
- 中文：Noto Sans SC Black 18pt，描边 2，阴影 1

## 命令行选项

```
--input, -i          输入目录（包含视频文件，默认：当前目录）
--output, -o         输出目录（默认：./output）
--whisper-model      tiny/base/small/medium/large（默认：medium）
--skip-translation   跳过中文翻译
--skip-titles        跳过标题/介绍生成
--skip-burn          仅生成 SRT/文字稿，不输出视频
--font-en            英文字体（默认：Futura）
--font-zh            中文字体（默认：Noto Sans SC Black）
--landscape          强制横屏样式（未设置时自动检测）
--verbose, -v        显示详细的 FFmpeg 输出
```

## 依赖

- **Python 3.9+**
- **FFmpeg** — `brew install ffmpeg`
- **OpenAI Whisper** — `pip3 install openai-whisper`
- **Anthropic SDK**（可选） — `pip3 install anthropic`

设置 `ANTHROPIC_API_KEY` 环境变量以启用翻译和标题生成功能。没有 API key 时，流水线仍可用于转录和字幕烧录。

## 支持格式

- 输入：`.mp4`、`.mov`
- 方向：竖屏和横屏（自动检测）
- 文件名中的特殊字符会自动处理

## 社交媒体元数据格式

标题：每个视频 2 个英文 + 2 个中文选项

介绍文字：
- 英文：YouTube Shorts、Instagram（轻松风格）、LinkedIn（专业风格）
- 中文：Twitter + 微信共用一个版本

## 许可证

MIT

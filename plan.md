# Unified Podcast Shorts Processing Pipeline

---

## Latest Changes (2026-05-21)

> 2026-10-09：模型调用已改走订阅上的 `claude -p`（`claude_cli.py`），不再需要 ANTHROPIC_API_KEY，也不用再装 `anthropic`。

新增 `--bilingual` 模式 + `_post.txt` 文案输出，对齐 Bear 的中英双平台发布工作流。

### `--bilingual` 双语单视频模式
- 开启时输出**一个** `_BI.mp4`（ZH 上 + EN 下），跳过 `_EN.mp4` / `_ZH.mp4` 两个单语视频
- 复用 `youtube-copilot/topic-subtitle` 已验证的样式：白字 #FFFFFF + 蓝边 #0B3589（ASS `&H0089350B`），BorderStyle=1
- 字体：ZH = Noto Sans SC Black Bold，EN = Helvetica Neue Light（可用 `--font-bi-en` / `--font-bi-zh` 覆盖）
- 横版样式：ZH 18pt MarginV=22 / EN 12pt MarginV=10
- 竖版样式：ZH 14pt MarginV=54 / EN 10pt MarginV=40
- 单次 ffmpeg 调用，chained subtitles filter，无需 ASS 合并
- 不开 `--bilingual` 时行为不变（仍产出双单语视频）

### `_post.txt` 发布文案
- 每个视频自动生成 `_post.txt`：Twitter（中文）+ LinkedIn（英文），可直接复制粘贴
- 修改 `generate_metadata` 的 prompt 增加两个字段：
  - `twitter_zh`：280 字符内中文 Twitter 帖子
  - `linkedin_en`：3-5 段 LinkedIn 长文，**British English**，无 emoji 无 hashtag，结尾轻 CTA
- 新增 `write_post_txt()` 函数，落地为可读 .txt 格式（双语分块 + 参考标题）
- 流水线步骤数从 7 步变成 6 步（bilingual 模式下）

### 验证
- 三个 4K 横版短片（24s/36s/61s）跑通 `--bilingual --whisper-model large`
- 三个 `_BI.mp4` 烧录正常，三个 `_post.txt` 文案合格
- 已知坑：`generate_metadata` 偶发 JSON 解析失败（Claude 返回引号转义错误），可单独重跑修复

### 已知小问题（待修）
- pipeline 会把 input 目录里 `_sub.mp4` / `_BI.mp4` 这类**已含烧录字幕的文件**当成新视频再处理一遍（造成重复字幕烧录）。修复思路：input 扫描时过滤掉 `_sub|_BI|_EN|_ZH` 后缀
- `generate_metadata` 没有像 youtube-copilot 那样做 chunked + verification，长 transcript 仍可能截断（短视频暂不受影响）

---

## Latest Changes (2026-04-07)

字幕样式从「描边+阴影」改为「实心背景框」：

- **配色**：背景 `#1C1C1E` 深灰，文字 `#F8D74A` 黄色（之前是白字+黑描边+阴影）
- **BorderStyle**：`1` → `4`（实心框）
- **关键坑**：BorderStyle=4 下 `OutlineColour` 仍在画字符级描边，必须设成跟 `BackColour` 同色才不会出现黑色 halo（详见 `docs/lessons.md`）
- **单行强制**：新增 `split_whisper_segments` / `split_srt_segments_zh`，按字符上限拆分 Whisper 段落，时间按字符数比例分配
  - 阈值：横版 EN 40 / ZH 20，竖版 EN 22 / ZH 12

---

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

---
---

# 统一播客短视频处理流水线

## 背景

你有多个播客短视频，需要一个精简的一键工作流来：
1. 将音频转录为英文字幕
2. 翻译为中文字幕
3. 生成社交媒体标题和介绍文字
4. 将样式化字幕烧录到每个视频的两个版本中（英文版 + 中文版）

目前需要运行 3 个不同的脚本。本计划将所有功能合并到 `Shorts-subtitle/` 目录下的一个 `process.py` 脚本中。

---

## 我们要构建的东西

一个 Python 脚本：**`process.py`**

用法：
```bash
python3 process.py --input ./videos --output ./output
```

将 MP4 文件放入输入文件夹，运行命令，所有输出都在输出文件夹中。

---

## 输出结构（每个视频）

```
output/
  video_name/
    video_name_en.srt           # 英文字幕（全大写）
    video_name_zh.srt           # 中文字幕
    video_name_transcript.txt   # 完整文字稿
    video_name_metadata.json    # 社交媒体标题 + 介绍
    video_name_EN.mp4           # 烧录英文字幕的视频
    video_name_ZH.mp4           # 烧录中文字幕的视频
  summary.md                    # 所有视频的标题/介绍汇总
```

---

## 处理流水线（每个视频 7 步）

| 步骤 | 操作 | 工具 |
|------|------|------|
| 1 | 提取音频（16kHz 单声道 WAV） | ffmpeg |
| 2 | 语音转文字 | Whisper `small` 模型 |
| 3 | 生成英文 SRT（全大写） | Python |
| 4 | 翻译为中文 SRT | Claude API（批量） |
| 5 | 生成标题 + 介绍文字 | Claude API |
| 6 | 将英文字幕烧录到视频 | ffmpeg |
| 7 | 将中文字幕烧录到视频 | ffmpeg |

---

## 字幕样式（匹配截图效果）

白色粗体全大写文字，黑色粗描边加阴影——无背景框：

| 参数 | 值 | 说明 |
|------|------|------|
| BorderStyle | 1 | 描边 + 阴影（不是 4 = 背景框） |
| Bold | 1 | 粗体 |
| PrimaryColour | `&H00FFFFFF` | 白色文字 |
| OutlineColour | `&H00000000` | 黑色描边 |
| Outline | 3 | 粗描边，小屏幕上保持可读性 |
| Shadow | 2 | 投影增加立体感 |
| Alignment | 2 | 底部居中 |
| MarginV | 60 | 距底部边缘的距离 |
| 字体（英文） | Futura，大小 28 | 干净的粗体无衬线字体，macOS 自带 |
| 字体（中文） | Heiti SC，大小 32 | 简体中文无衬线字体，macOS 自带 |
| 文字大小写 | 全大写 | 在 Python 写入英文 SRT 时应用 |

---

## 命令行选项

```
--input, -i      输入目录（包含 MP4 文件，默认：当前目录）
--output, -o     输出目录（默认：./output）
--whisper-model  Whisper 模型：tiny/base/small/medium/large（默认：small）
--skip-translation  跳过中文翻译（不需要 API）
--skip-titles       跳过标题/介绍生成
--skip-burn         仅生成 SRT/文字稿，不输出视频
--font-en        英文字体（默认：Futura）
--font-zh        中文字体（默认：Heiti SC）
--verbose, -v    显示详细的 ffmpeg 输出
```

---

## 关键设计决策

1. **单文件**（约 400 行）— 与现有项目风格一致，易于运行和分享
2. **批量翻译** — 所有字幕片段通过一次 API 调用发送给 Claude，而非逐条翻译（更快、更便宜、更一致）
3. **顺序处理** — 视频逐个处理，避免 Whisper 的内存问题
4. **输出文件名净化** — 文件名中的特殊字符替换为下划线，确保文件系统和 ffmpeg 的兼容性
5. **优雅降级** — 如果 Claude API 不可用，转录和字幕烧录仍然可以正常工作（英文 SRT 复制为中文占位符）
6. **Claude API** 同时用于翻译和标题生成（使用 `claude-3-haiku-20240307` — 快速且便宜，可配置）

---

## 实施步骤

### 步骤 1：创建 `process.py`，包含导入、常量和命令行参数解析
- 定义字幕样式常量（英文和中文）
- 使用 argparse 设置所有选项
- 包含 whisper、anthropic、ffmpeg 的启动检查

### 步骤 2：实现工具函数
- `sanitize_filename()` — 清理文件名中的特殊字符
- `format_timestamp()` — 秒数转 SRT 时间戳格式
- `parse_srt()` / `write_srt()` — SRT 文件读写
- 复用现有 `process_videos.py` 和 `fix_and_translate.py` 中的模式

### 步骤 3：实现核心流水线函数
- `extract_audio()` — ffmpeg 音频提取
- `transcribe_audio()` — Whisper 语音转文字
- `create_english_srt()` — 生成全大写英文 SRT
- `translate_srt()` — 批量 Claude API 翻译
- `generate_metadata()` — Claude API 标题/介绍生成
- `burn_subtitles()` — ffmpeg 字幕烧录（描边样式）

### 步骤 4：实现编排逻辑
- `process_single_video()` — 对一个视频执行全部 7 步
- `main()` — 发现视频文件、加载模型、处理所有视频
- `print_summary()` — 写入 summary.md 并输出结果

### 步骤 5：端到端测试
- 使用现有测试视频运行
- 验证字幕样式是否与截图一致
- 验证中文翻译质量
- 验证元数据 JSON 输出

---

## 参考文件（复用现有模式）

| 文件 | 复用内容 |
|------|----------|
| `Shorts for podcast/process_videos.py` | 音频提取、Whisper 转录、SRT 生成、时间戳格式化 |
| `Shorts for podcast/fix_and_translate.py` | SRT 解析正则、Claude API 翻译模式 |
| `Shorts for podcast/burn_with_style.py` | ffmpeg ASS force_style 参数构建 |
| `Shorts for podcast/burn_subs_fixed.py` | 特殊字符处理、临时文件方案 |

---

## 依赖

已有：`ffmpeg`、`python3`、`whisper`（openai-whisper）
可能需要安装：`pip3 install anthropic`（用于 Claude API）

---

## 验证

1. 将测试 MP4 文件放入输入文件夹
2. 运行 `python3 process.py --input ./test_videos --output ./test_output`
3. 检查每个视频是否生成了全部 7 个输出文件
4. 目视验证 `_EN.mp4` 输出的字幕样式是否与截图一致（白色粗体文字、黑色粗描边、底部居中、全大写）
5. 验证中文字幕翻译是否准确、可读
6. 检查 `summary.md` 是否包含可用的社交媒体标题和介绍

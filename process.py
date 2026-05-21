#!/usr/bin/env python3
"""
Unified podcast shorts processing pipeline.

Transcribes, translates, generates metadata, and burns styled subtitles
into social media-ready short videos — all in one command.

Usage:
    python3 process.py --input ./videos --output ./output
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Load .env from project dir (falls back gracefully if python-dotenv not installed)
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Whisper needs this on some macOS installs
sys.path.append("/Users/bearliu/Library/Python/3.9/lib/python/site-packages")

CLAUDE_MODEL = os.getenv("SHORTS_CLAUDE_MODEL", "claude-haiku-4-5-20251001")

# --- Portrait (vertical) subtitle styles ---
EN_STYLE_PORTRAIT = (
    "Fontname={font},"
    "Fontsize=12,"
    "Spacing=-1,"
    "PrimaryColour=&H004AD7F8,"
    "OutlineColour=&H001E1C1C,"
    "BackColour=&H001E1C1C,"
    "Bold=1,"
    "BorderStyle=4,"
    "Outline=6,"
    "Shadow=0,"
    "Alignment=2,"
    "MarginL=40,"
    "MarginR=40,"
    "MarginV=50"
)

ZH_STYLE_PORTRAIT = (
    "Fontname={font},"
    "Fontsize=14,"
    "PrimaryColour=&H004AD7F8,"
    "OutlineColour=&H001E1C1C,"
    "BackColour=&H001E1C1C,"
    "Bold=1,"
    "BorderStyle=4,"
    "Outline=6,"
    "Shadow=0,"
    "Alignment=2,"
    "MarginL=40,"
    "MarginR=40,"
    "MarginV=50"
)

# --- Landscape (horizontal) subtitle styles ---
EN_STYLE_LANDSCAPE = (
    "Fontname={font},"
    "Fontsize=16,"
    "Spacing=0,"
    "PrimaryColour=&H004AD7F8,"
    "OutlineColour=&H001E1C1C,"
    "BackColour=&H001E1C1C,"
    "Bold=1,"
    "BorderStyle=4,"
    "Outline=8,"
    "Shadow=0,"
    "Alignment=2,"
    "MarginL=80,"
    "MarginR=80,"
    "MarginV=30"
)

ZH_STYLE_LANDSCAPE = (
    "Fontname={font},"
    "Fontsize=18,"
    "PrimaryColour=&H004AD7F8,"
    "OutlineColour=&H001E1C1C,"
    "BackColour=&H001E1C1C,"
    "Bold=1,"
    "BorderStyle=4,"
    "Outline=8,"
    "Shadow=0,"
    "Alignment=2,"
    "MarginL=80,"
    "MarginR=80,"
    "MarginV=30"
)

# --- Bilingual styles (ZH on top + EN on bottom, white + dark blue outline) ---
# Mirrors youtube-copilot/topic-subtitle visual brand. OutlineColour=&H0089350B
# is RGB #0B3589 (ASS uses BGR + alpha).
FONT_BI_EN = "Helvetica Neue Light"
FONT_BI_ZH = "Noto Sans SC Black"

BI_EN_STYLE_LANDSCAPE = (
    "Fontname={font},"
    "Fontsize=12,"
    "Bold=0,"
    "PrimaryColour=&H00FFFFFF,"
    "OutlineColour=&H0089350B,"
    "BorderStyle=1,"
    "Outline=3,"
    "Shadow=0,"
    "Alignment=2,"
    "MarginL=0,"
    "MarginR=0,"
    "MarginV=10"
)

BI_ZH_STYLE_LANDSCAPE = (
    "Fontname={font},"
    "Fontsize=18,"
    "Bold=1,"
    "PrimaryColour=&H00FFFFFF,"
    "OutlineColour=&H0089350B,"
    "BorderStyle=1,"
    "Outline=3,"
    "Shadow=0,"
    "Alignment=2,"
    "MarginL=0,"
    "MarginR=0,"
    "MarginV=22"
)

BI_EN_STYLE_PORTRAIT = (
    "Fontname={font},"
    "Fontsize=10,"
    "Bold=0,"
    "PrimaryColour=&H00FFFFFF,"
    "OutlineColour=&H0089350B,"
    "BorderStyle=1,"
    "Outline=2,"
    "Shadow=0,"
    "Alignment=2,"
    "MarginL=0,"
    "MarginR=0,"
    "MarginV=40"
)

BI_ZH_STYLE_PORTRAIT = (
    "Fontname={font},"
    "Fontsize=14,"
    "Bold=1,"
    "PrimaryColour=&H00FFFFFF,"
    "OutlineColour=&H0089350B,"
    "BorderStyle=1,"
    "Outline=2,"
    "Shadow=0,"
    "Alignment=2,"
    "MarginL=0,"
    "MarginR=0,"
    "MarginV=54"
)

# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------


def is_audio_only(file_path: str) -> bool:
    """Return True if the file has no video stream (e.g. MP3, M4A)."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=codec_type", "-of", "csv=p=0",
         file_path],
        capture_output=True, text=True,
    )
    return not probe.stdout.strip()


def is_landscape(video_path: str) -> bool:
    """Return True if the video is landscape (width > height)."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "csv=p=0",
         video_path],
        capture_output=True, text=True,
    )
    output = probe.stdout.strip()
    if not output or "," not in output:
        return False
    w, h = output.split(",")
    return int(w) > int(h)


def sanitize_filename(name: str) -> str:
    """Replace special characters with underscores for safe filesystem use."""
    return re.sub(r"[^\w\-.]", "_", name)


def format_timestamp(seconds: float) -> str:
    """Convert seconds to SRT timestamp (HH:MM:SS,mmm)."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def parse_srt(path: str) -> list[dict]:
    """Parse an SRT file into a list of {index, time, text} dicts."""
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = (
        r"(\d+)\n"
        r"(\d{2}:\d{2}:\d{2},\d{3} --> \d{2}:\d{2}:\d{2},\d{3})\n"
        r"(.*?)(?=\n\n|\n*\Z)"
    )
    matches = re.findall(pattern, content, re.DOTALL)
    return [
        {"index": m[0], "time": m[1], "text": m[2].strip()}
        for m in matches
    ]


def write_srt(segments: list[dict], path: str) -> None:
    """Write a list of {index, time, text} dicts to an SRT file."""
    with open(path, "w", encoding="utf-8") as f:
        for seg in segments:
            f.write(f"{seg['index']}\n{seg['time']}\n{seg['text']}\n\n")


# ---------------------------------------------------------------------------
# Pipeline steps
# ---------------------------------------------------------------------------


def extract_audio(video_path: str, audio_path: str) -> None:
    """Extract 16 kHz mono WAV from a video file."""
    cmd = [
        "ffmpeg", "-i", video_path,
        "-vn", "-acodec", "pcm_s16le",
        "-ar", "16000", "-ac", "1",
        audio_path, "-y", "-loglevel", "error",
    ]
    subprocess.run(cmd, check=True)


def transcribe_audio(audio_path: str, model) -> dict:
    """Transcribe audio using Whisper. Returns the full result dict."""
    return model.transcribe(audio_path, language="en", task="transcribe")


# Max characters per subtitle line (single-line rule, no wrapping)
MAX_CHARS_EN_PORTRAIT = 22
MAX_CHARS_EN_LANDSCAPE = 40
MAX_CHARS_ZH_PORTRAIT = 12
MAX_CHARS_ZH_LANDSCAPE = 20


def _split_en_text(text: str, max_chars: int) -> list[str]:
    """Split English text into chunks no longer than max_chars, at word boundaries."""
    words = text.split()
    chunks: list[str] = []
    cur = ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            chunks.append(cur)
            cur = w
    if cur:
        chunks.append(cur)
    return chunks


def _split_zh_text(text: str, max_chars: int) -> list[str]:
    """Split Chinese text into chunks no longer than max_chars, preferring punctuation breaks."""
    if len(text) <= max_chars:
        return [text]
    # Prefer breaks at punctuation
    punct = "，。！？；：、,.!?;:"
    chunks: list[str] = []
    cur = ""
    for ch in text:
        cur += ch
        if len(cur) >= max_chars:
            # Try to back off to nearest punctuation within last few chars
            chunks.append(cur)
            cur = ""
        elif ch in punct and len(cur) >= max_chars * 0.6:
            chunks.append(cur)
            cur = ""
    if cur:
        chunks.append(cur)
    return chunks


def split_whisper_segments(segments: list[dict], max_chars: int) -> list[dict]:
    """Split Whisper segments whose text exceeds max_chars into multiple sub-segments.

    Timing is allocated proportionally by character count.
    Returns a new list of segments with {start, end, text}.
    """
    out: list[dict] = []
    for seg in segments:
        text = seg["text"].strip()
        if len(text) <= max_chars:
            out.append({"start": seg["start"], "end": seg["end"], "text": text})
            continue
        chunks = _split_en_text(text, max_chars)
        if not chunks:
            out.append({"start": seg["start"], "end": seg["end"], "text": text})
            continue
        total = sum(len(c) for c in chunks)
        start = seg["start"]
        duration = seg["end"] - seg["start"]
        cursor = start
        for i, c in enumerate(chunks):
            if i == len(chunks) - 1:
                end = seg["end"]
            else:
                end = cursor + duration * len(c) / total
            out.append({"start": cursor, "end": end, "text": c})
            cursor = end
    return out


def split_srt_segments_zh(segments: list[dict], max_chars: int) -> list[dict]:
    """Split Chinese SRT segments whose text exceeds max_chars. Works on parsed SRT dicts."""
    out: list[dict] = []
    idx = 1
    for seg in segments:
        text = seg["text"].strip()
        if len(text) <= max_chars:
            out.append({"index": str(idx), "time": seg["time"], "text": text})
            idx += 1
            continue
        # Parse time string back to floats
        m = re.match(
            r"(\d{2}):(\d{2}):(\d{2}),(\d{3}) --> (\d{2}):(\d{2}):(\d{2}),(\d{3})",
            seg["time"],
        )
        if not m:
            out.append({"index": str(idx), "time": seg["time"], "text": text})
            idx += 1
            continue
        h1, m1, s1, ms1, h2, m2, s2, ms2 = map(int, m.groups())
        start = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000
        end = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000
        chunks = _split_zh_text(text, max_chars)
        total = sum(len(c) for c in chunks) or 1
        cursor = start
        for i, c in enumerate(chunks):
            if i == len(chunks) - 1:
                sub_end = end
            else:
                sub_end = cursor + (end - start) * len(c) / total
            out.append({
                "index": str(idx),
                "time": f"{format_timestamp(cursor)} --> {format_timestamp(sub_end)}",
                "text": c,
            })
            idx += 1
            cursor = sub_end
    return out


def create_english_srt(segments: list[dict], output_path: str) -> list[dict]:
    """Generate an SRT file with ALL-CAPS English text. Returns parsed segments.

    Note: expects segments to already be split to respect max_chars.
    """
    srt_segments = []
    for i, seg in enumerate(segments, 1):
        srt_segments.append({
            "index": str(i),
            "time": (
                f"{format_timestamp(seg['start'])} --> "
                f"{format_timestamp(seg['end'])}"
            ),
            "text": seg["text"].strip().upper(),
        })
    write_srt(srt_segments, output_path)
    return srt_segments


def translate_srt(
    en_segments: list[dict], output_path: str, api_key: str | None
) -> bool:
    """Translate English SRT segments to Chinese via Claude API (batch).

    Returns True if translation succeeded, False if it fell back to copying
    the English text.
    """
    if not api_key:
        # Graceful degradation: copy English as placeholder
        write_srt(en_segments, output_path)
        return False

    try:
        import anthropic
    except ImportError:
        print("    anthropic package not installed — skipping translation")
        write_srt(en_segments, output_path)
        return False

    # Build a single prompt with all segments for batch translation
    lines = []
    for seg in en_segments:
        lines.append(f"[{seg['index']}] {seg['text']}")
    joined = "\n".join(lines)

    prompt = (
        "Translate the following English subtitle lines to Simplified Chinese. "
        "Keep the [number] prefix for each line. Return ONLY the translated lines, "
        "one per line, preserving the [number] prefix. Do not add any explanation.\n\n"
        f"{joined}"
    )

    try:
        client = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )
        response_text = message.content[0].text.strip()

        # Parse response — expect lines like "[1] 翻译内容"
        translation_map: dict[str, str] = {}
        for line in response_text.splitlines():
            line = line.strip()
            m = re.match(r"\[(\d+)\]\s*(.*)", line)
            if m:
                translation_map[m.group(1)] = m.group(2)

        zh_segments = []
        for seg in en_segments:
            zh_segments.append({
                "index": seg["index"],
                "time": seg["time"],
                "text": translation_map.get(seg["index"], seg["text"]),
            })

        write_srt(zh_segments, output_path)
        return True

    except Exception as e:
        print(f"    Translation error: {e}")
        write_srt(en_segments, output_path)
        return False


def generate_metadata(
    transcript: str, video_name: str, api_key: str | None
) -> dict:
    """Generate social media titles and descriptions via Claude API.

    Returns a dict with:
      titles_en: 2 English title options
      titles_zh: 2 Chinese title options
      descriptions_en: {youtube_shorts, instagram, linkedin}
      description_zh: single Chinese description (Twitter + WeChat)
    """
    empty = {
        "titles_en": [], "titles_zh": [],
        "descriptions_en": {}, "description_zh": "",
        "twitter_zh": "", "linkedin_en": "",
    }
    if not api_key:
        return empty

    try:
        import anthropic
    except ImportError:
        return empty

    prompt = (
        "Based on the following podcast transcript, generate social media titles "
        "and descriptions.\n\n"
        "Return ONLY valid JSON with this exact structure:\n"
        "{\n"
        '  "titles_en": ["english_title_1", "english_title_2"],\n'
        '  "titles_zh": ["中文标题1", "中文标题2"],\n'
        '  "descriptions_en": {\n'
        '    "youtube_shorts": "casual description with hashtags",\n'
        '    "instagram": "casual description with more hashtags",\n'
        '    "linkedin": "professional description, no hashtags"\n'
        "  },\n"
        '  "description_zh": "单条中文介绍，适用于Twitter和微信，带hashtag",\n'
        '  "twitter_zh": "中文 Twitter 帖子，280字符内，可带 1-2 个 hashtag",\n'
        '  "linkedin_en": "Long-form LinkedIn post, 3-5 short paragraphs, professional tone, no emojis, no hashtags, end with a soft CTA"\n'
        "}\n\n"
        "Guidelines:\n"
        "- Titles: punchy, under 60 characters, with hooks. Provide 2 options each.\n"
        "- YouTube Shorts & Instagram: casual, friendly tone with hashtags\n"
        "- LinkedIn (descriptions_en.linkedin): one-paragraph professional summary, no hashtags\n"
        "- Chinese description: one version that works for both Twitter and WeChat\n"
        "- twitter_zh: standalone Chinese post, 280 chars max, conversational, ends with a clear takeaway or question\n"
        "- linkedin_en: standalone long-form post (3-5 short paragraphs), British English spelling (-ise/-our), professional but conversational, no emojis or hashtags, end with a soft CTA or open question\n\n"
        f"Transcript:\n{transcript[:3000]}"
    )

    try:
        client = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        text = message.content[0].text.strip()
        json_match = re.search(r"\{[\s\S]*\}", text)
        if json_match:
            return json.loads(json_match.group())
    except Exception as e:
        print(f"    Metadata generation error: {e}")

    return empty


def burn_subtitles(
    video_path: str,
    srt_path: str,
    output_path: str,
    style_template: str,
    font: str,
    verbose: bool = False,
) -> bool:
    """Burn subtitles into a video using ffmpeg with ASS force_style.

    Uses a temp-file approach to handle special characters in paths.
    """
    style = style_template.format(font=font)

    # Copy SRT to a temp file with a safe name to avoid ffmpeg filter issues
    tmp_dir = tempfile.mkdtemp()
    tmp_srt = os.path.join(tmp_dir, "subs.srt")
    shutil.copy2(srt_path, tmp_srt)

    loglevel = "info" if verbose else "error"
    cmd = [
        "ffmpeg",
        "-i", video_path,
        "-vf", f"subtitles={tmp_srt}:force_style='{style}'",
        "-c:a", "copy",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        output_path,
        "-y",
        "-loglevel", loglevel,
    ]

    try:
        subprocess.run(cmd, capture_output=not verbose, text=True, check=True)
        return True
    except subprocess.CalledProcessError as e:
        if not verbose and e.stderr:
            print(f"    ffmpeg error: {e.stderr[-300:]}")
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def write_post_txt(metadata: dict, output_path: Path, video_name: str) -> None:
    """Write a ready-to-paste social post file: Twitter (ZH) + LinkedIn (EN).

    Falls back to descriptions_en.linkedin / description_zh when the dedicated
    twitter_zh / linkedin_en fields are missing (older runs).
    """
    twitter_zh = metadata.get("twitter_zh") or metadata.get("description_zh") or ""
    desc_en = metadata.get("descriptions_en") or {}
    linkedin_en = (
        metadata.get("linkedin_en")
        or (desc_en.get("linkedin") if isinstance(desc_en, dict) else "")
        or ""
    )

    titles_en = metadata.get("titles_en") or []
    titles_zh = metadata.get("titles_zh") or []

    lines = []
    lines.append(f"# {video_name}")
    lines.append("")
    lines.append("=" * 60)
    lines.append("TWITTER (中文)")
    lines.append("=" * 60)
    lines.append("")
    lines.append(twitter_zh or "[未生成 — 检查 ANTHROPIC_API_KEY]")
    lines.append("")
    lines.append("")
    lines.append("=" * 60)
    lines.append("LINKEDIN (English)")
    lines.append("=" * 60)
    lines.append("")
    lines.append(linkedin_en or "[Not generated — check ANTHROPIC_API_KEY]")
    lines.append("")
    lines.append("")
    if titles_en or titles_zh:
        lines.append("-" * 60)
        lines.append("Reference titles (pick / adapt as needed)")
        lines.append("-" * 60)
        if titles_en:
            lines.append("EN:")
            for i, t in enumerate(titles_en, 1):
                lines.append(f"  {i}. {t}")
        if titles_zh:
            lines.append("ZH:")
            for i, t in enumerate(titles_zh, 1):
                lines.append(f"  {i}. {t}")
        lines.append("")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def burn_bilingual(
    video_path: str,
    en_srt_path: str,
    zh_srt_path: str,
    output_path: str,
    landscape: bool,
    font_en: str = FONT_BI_EN,
    font_zh: str = FONT_BI_ZH,
    verbose: bool = False,
) -> bool:
    """Burn ZH (top) + EN (bottom) onto a video in a single ffmpeg pass.

    Uses topic-subtitle's validated white-text + dark-blue-outline brand.
    Switches font size and bottom margin between landscape and portrait.
    """
    en_tpl = BI_EN_STYLE_LANDSCAPE if landscape else BI_EN_STYLE_PORTRAIT
    zh_tpl = BI_ZH_STYLE_LANDSCAPE if landscape else BI_ZH_STYLE_PORTRAIT
    en_style = en_tpl.format(font=font_en)
    zh_style = zh_tpl.format(font=font_zh)

    tmp_dir = tempfile.mkdtemp(prefix="shorts_bi_")
    tmp_en = os.path.join(tmp_dir, "en.srt")
    tmp_zh = os.path.join(tmp_dir, "zh.srt")
    shutil.copy2(en_srt_path, tmp_en)
    shutil.copy2(zh_srt_path, tmp_zh)

    vf = (
        f"subtitles={tmp_en}:force_style='{en_style}',"
        f"subtitles={tmp_zh}:force_style='{zh_style}'"
    )

    loglevel = "info" if verbose else "error"
    cmd = [
        "ffmpeg",
        "-i", video_path,
        "-vf", vf,
        "-c:a", "copy",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        output_path,
        "-y",
        "-loglevel", loglevel,
    ]

    try:
        subprocess.run(cmd, capture_output=not verbose, text=True, check=True)
        return True
    except subprocess.CalledProcessError as e:
        if not verbose and e.stderr:
            print(f"    ffmpeg error: {e.stderr[-300:]}")
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def process_single_video(
    video_path: Path,
    output_dir: Path,
    whisper_model,
    args,
    api_key: str | None,
) -> dict:
    """Run the full 7-step pipeline on a single video. Returns a result dict."""

    raw_name = video_path.stem
    safe_name = sanitize_filename(raw_name)
    video_out = output_dir / safe_name
    video_out.mkdir(parents=True, exist_ok=True)

    # Detect if audio-only
    audio_only = is_audio_only(str(video_path))

    # Detect orientation: --landscape flag or auto-detect
    if audio_only:
        landscape = False
        orientation = "audio-only"
    else:
        landscape = args.landscape or is_landscape(str(video_path))
        orientation = "landscape" if landscape else "portrait"
    en_style = EN_STYLE_LANDSCAPE if landscape else EN_STYLE_PORTRAIT
    zh_style = ZH_STYLE_LANDSCAPE if landscape else ZH_STYLE_PORTRAIT

    result = {"video": raw_name, "safe_name": safe_name, "steps": {}}

    # --- Step 1: Extract audio ---
    print(f"  Detected: {orientation} ({video_path.name})")
    print("  [1/7] Extracting audio...")
    audio_path = video_out / f"{safe_name}.wav"
    extract_audio(str(video_path), str(audio_path))
    result["steps"]["extract_audio"] = True

    # --- Step 2: Transcribe ---
    print("  [2/7] Transcribing with Whisper...")
    whisper_result = transcribe_audio(str(audio_path), whisper_model)
    transcript = whisper_result["text"].strip()

    transcript_path = video_out / f"{safe_name}_transcript.txt"
    with open(transcript_path, "w", encoding="utf-8") as f:
        f.write(transcript)
    result["steps"]["transcribe"] = True

    # Clean up audio
    audio_path.unlink(missing_ok=True)

    # --- Step 3: English SRT (ALL CAPS, single-line enforced) ---
    print("  [3/7] Generating English SRT...")
    srt_en_path = video_out / f"{safe_name}_en.srt"
    max_en = MAX_CHARS_EN_LANDSCAPE if landscape else MAX_CHARS_EN_PORTRAIT
    max_zh = MAX_CHARS_ZH_LANDSCAPE if landscape else MAX_CHARS_ZH_PORTRAIT
    split_segments = split_whisper_segments(whisper_result["segments"], max_en)
    en_segments = create_english_srt(split_segments, str(srt_en_path))
    result["steps"]["english_srt"] = True

    # --- Step 4: Chinese translation (single-line enforced) ---
    srt_zh_path = video_out / f"{safe_name}_zh.srt"
    if args.skip_translation:
        print("  [4/7] Skipping translation (--skip-translation)")
        write_srt(en_segments, str(srt_zh_path))
        result["steps"]["translate"] = "skipped"
    else:
        print("  [4/7] Translating to Chinese...")
        ok = translate_srt(en_segments, str(srt_zh_path), api_key)
        result["steps"]["translate"] = "done" if ok else "fallback"
        if not ok:
            print("    (English copied as placeholder — no API key)")
        else:
            # Post-process: split any ZH segment that exceeds max_zh
            zh_parsed = parse_srt(str(srt_zh_path))
            zh_split = split_srt_segments_zh(zh_parsed, max_zh)
            write_srt(zh_split, str(srt_zh_path))

    # --- Step 5: Metadata / titles ---
    metadata_path = video_out / f"{safe_name}_metadata.json"
    if args.skip_titles:
        print("  [5/7] Skipping title generation (--skip-titles)")
        metadata = {}
        result["steps"]["metadata"] = "skipped"
    else:
        print("  [5/7] Generating titles & descriptions...")
        metadata = generate_metadata(transcript, safe_name, api_key)
        result["steps"]["metadata"] = "done" if metadata.get("titles_en") else "fallback"
        if not metadata.get("titles_en"):
            print("    (No API key — metadata skipped)")

    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    # Also write a ready-to-paste post.txt with Twitter (ZH) + LinkedIn (EN)
    post_path = video_out / f"{safe_name}_post.txt"
    write_post_txt(metadata, post_path, raw_name)
    result["post_txt"] = str(post_path)

    result["metadata"] = metadata

    if args.bilingual:
        # --- Step 6: Burn single bilingual video (ZH top + EN bottom) ---
        video_bi_path = video_out / f"{safe_name}_BI.mp4"
        if audio_only or args.skip_burn:
            print("  [6/6] Skipping burn (--skip-burn)")
            result["steps"]["burn_bilingual"] = "skipped"
        elif args.skip_translation:
            print("  [6/6] Skipping bilingual burn (--skip-translation: ZH SRT = EN copy)")
            result["steps"]["burn_bilingual"] = "skipped"
        else:
            print("  [6/6] Burning bilingual subtitles (ZH + EN)...")
            ok = burn_bilingual(
                str(video_path), str(srt_en_path), str(srt_zh_path),
                str(video_bi_path), landscape,
                args.font_bi_en, args.font_bi_zh, args.verbose,
            )
            result["steps"]["burn_bilingual"] = "done" if ok else "failed"
            if ok:
                print(f"    -> {video_bi_path.name}")
            else:
                print("    FAILED — check ffmpeg output with --verbose")
    else:
        # --- Step 6: Burn English subtitles ---
        video_en_path = video_out / f"{safe_name}_EN.mp4"
        if audio_only or args.skip_burn:
            print("  [6/7] Skipping burn (--skip-burn)")
            result["steps"]["burn_en"] = "skipped"
        else:
            print("  [6/7] Burning English subtitles...")
            ok = burn_subtitles(
                str(video_path), str(srt_en_path), str(video_en_path),
                en_style, args.font_en, args.verbose,
            )
            result["steps"]["burn_en"] = "done" if ok else "failed"
            if ok:
                print(f"    -> {video_en_path.name}")
            else:
                print("    FAILED — check ffmpeg output with --verbose")

        # --- Step 7: Burn Chinese subtitles ---
        video_zh_path = video_out / f"{safe_name}_ZH.mp4"
        if audio_only or args.skip_burn:
            print("  [7/7] Skipping burn (--skip-burn)")
            result["steps"]["burn_zh"] = "skipped"
        else:
            print("  [7/7] Burning Chinese subtitles...")
            ok = burn_subtitles(
                str(video_path), str(srt_zh_path), str(video_zh_path),
                zh_style, args.font_zh, args.verbose,
            )
            result["steps"]["burn_zh"] = "done" if ok else "failed"
            if ok:
                print(f"    -> {video_zh_path.name}")
            else:
                print("    FAILED — check ffmpeg output with --verbose")

    return result


def write_summary(results: list[dict], output_dir: Path) -> None:
    """Write summary.md aggregating titles/descriptions for all videos."""
    summary_path = output_dir / "summary.md"
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("# Podcast Shorts — Titles & Descriptions\n\n")
        for r in results:
            f.write(f"## {r['video']}\n\n")
            meta = r.get("metadata", {})

            if meta.get("titles_en"):
                f.write("### English Titles (pick one)\n")
                for i, t in enumerate(meta["titles_en"], 1):
                    f.write(f"{i}. {t}\n")
                f.write("\n")

            if meta.get("titles_zh"):
                f.write("### 中文标题 (选一个)\n")
                for i, t in enumerate(meta["titles_zh"], 1):
                    f.write(f"{i}. {t}\n")
                f.write("\n")

            desc_en = meta.get("descriptions_en", {})
            if isinstance(desc_en, dict) and desc_en:
                f.write("### English Descriptions\n")
                if desc_en.get("youtube_shorts"):
                    f.write(f"- **YouTube Shorts**: {desc_en['youtube_shorts']}\n")
                if desc_en.get("instagram"):
                    f.write(f"- **Instagram**: {desc_en['instagram']}\n")
                if desc_en.get("linkedin"):
                    f.write(f"- **LinkedIn**: {desc_en['linkedin']}\n")
                f.write("\n")

            desc_zh = meta.get("description_zh", "")
            if desc_zh:
                f.write("### 中文介绍 (Twitter + 微信)\n")
                f.write(f"{desc_zh}\n\n")

            f.write("---\n\n")

    print(f"\nSummary written to {summary_path}")


# ---------------------------------------------------------------------------
# CLI & main
# ---------------------------------------------------------------------------


def check_dependencies(args) -> bool:
    """Verify that required tools are available."""
    ok = True

    # ffmpeg
    try:
        subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True, check=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("ERROR: ffmpeg not found. Install it first.")
        ok = False

    # whisper
    try:
        import whisper  # noqa: F401
    except ImportError:
        print("ERROR: openai-whisper not found. Run: pip3 install openai-whisper")
        ok = False

    # anthropic (optional)
    if not args.skip_translation or not args.skip_titles:
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            print(
                "WARNING: ANTHROPIC_API_KEY not set. "
                "Translation and title generation will be skipped."
            )
        try:
            import anthropic  # noqa: F401
        except ImportError:
            if api_key:
                print(
                    "WARNING: anthropic package not installed. "
                    "Run: pip3 install anthropic"
                )

    return ok


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Unified podcast shorts processing pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python3 process.py -i ./videos -o ./output\n"
            "  python3 process.py -i ./videos --skip-translation --skip-titles\n"
            "  python3 process.py -i ./videos --whisper-model large --verbose\n"
        ),
    )
    parser.add_argument(
        "--input", "-i", default=".",
        help="Input directory containing MP4 files (default: current dir)",
    )
    parser.add_argument(
        "--output", "-o", default="./output",
        help="Output directory (default: ./output)",
    )
    parser.add_argument(
        "--whisper-model", default="medium",
        choices=["tiny", "base", "small", "medium", "large"],
        help="Whisper model size (default: medium)",
    )
    parser.add_argument(
        "--skip-translation", action="store_true",
        help="Skip Chinese translation (no API needed)",
    )
    parser.add_argument(
        "--skip-titles", action="store_true",
        help="Skip title/description generation",
    )
    parser.add_argument(
        "--skip-burn", action="store_true",
        help="Only generate SRT/transcript, no video output",
    )
    parser.add_argument(
        "--font-en", default="Futura",
        help="English subtitle font (default: Futura)",
    )
    parser.add_argument(
        "--font-zh", default="Noto Sans SC Black",
        help="Chinese subtitle font (default: Noto Sans SC Black)",
    )
    parser.add_argument(
        "--landscape", action="store_true",
        help="Force landscape subtitle style (auto-detected if not set)",
    )
    parser.add_argument(
        "--bilingual", action="store_true",
        help="Burn ONE bilingual video (ZH top + EN bottom) instead of _EN.mp4 + _ZH.mp4",
    )
    parser.add_argument(
        "--font-bi-en", default=FONT_BI_EN,
        help=f"Bilingual English font (default: {FONT_BI_EN})",
    )
    parser.add_argument(
        "--font-bi-zh", default=FONT_BI_ZH,
        help=f"Bilingual Chinese font (default: {FONT_BI_ZH})",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true",
        help="Show detailed ffmpeg output",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Resolve paths
    input_dir = Path(args.input).resolve()
    output_dir = Path(args.output).resolve()

    if not input_dir.is_dir():
        print(f"ERROR: Input directory does not exist: {input_dir}")
        sys.exit(1)

    # Find video files (mp4, mov)
    videos = sorted(
        f for f in input_dir.iterdir()
        if f.suffix.lower() in (".mp4", ".mov", ".mp3", ".m4a", ".wav")
    )
    if not videos:
        print(f"No media files found in {input_dir}")
        sys.exit(1)

    print(f"Found {len(videos)} file(s) in {input_dir}")
    print(f"Output directory: {output_dir}")
    print()

    # Check dependencies
    if not check_dependencies(args):
        sys.exit(1)

    # Load Whisper model
    import whisper

    print(f"Loading Whisper model '{args.whisper_model}'...")
    whisper_model = whisper.load_model(args.whisper_model)
    print("Whisper model loaded.\n")

    # API key
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # Create output dir
    output_dir.mkdir(parents=True, exist_ok=True)

    # Process each video
    results = []
    for idx, video in enumerate(videos, 1):
        print(f"{'=' * 60}")
        print(f"[{idx}/{len(videos)}] {video.name}")
        print(f"{'=' * 60}")

        try:
            result = process_single_video(
                video, output_dir, whisper_model, args, api_key,
            )
            results.append(result)
            print(f"  Done: {video.name}\n")
        except Exception as e:
            print(f"  FAILED: {e}\n")
            continue

    # Write summary
    if results:
        write_summary(results, output_dir)

    # Final report
    print(f"\n{'=' * 60}")
    print(f"COMPLETE — {len(results)}/{len(videos)} videos processed")
    print(f"{'=' * 60}")
    for r in results:
        steps = r["steps"]
        print(f"  {r['video']}")
        for step, status in steps.items():
            marker = "+" if status in (True, "done") else "-"
            print(f"    [{marker}] {step}: {status}")
    print()


if __name__ == "__main__":
    main()

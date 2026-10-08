"""Translation and metadata go through claude_cli (no network, no API key)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import claude_cli  # noqa: E402
import process  # noqa: E402

SEGMENTS = [
    {"index": "1", "time": "00:00:00,000 --> 00:00:01,000", "text": "Hello"},
    {"index": "2", "time": "00:00:01,000 --> 00:00:02,000", "text": "World"},
]


def _fake(calls, reply):
    def complete(system, user, model="sonnet", timeout=300):
        calls.append({"system": system, "user": user, "model": model})
        return reply
    return complete


def test_translate_goes_through_claude_cli(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    calls = []
    monkeypatch.setattr(claude_cli, "complete", _fake(calls, "[1] 你好\n[2] 世界"))
    out = tmp_path / "zh.srt"
    assert process.translate_srt(SEGMENTS, str(out)) is True
    assert "你好" in out.read_text(encoding="utf-8")
    assert calls[0]["model"] == process.CLAUDE_MODEL
    assert "[1] Hello" in calls[0]["user"]


def test_translate_failure_falls_back_to_english(monkeypatch, tmp_path):
    def boom(*a, **k):
        raise claude_cli.ClaudeCLIError("limit")
    monkeypatch.setattr(claude_cli, "complete", boom)
    out = tmp_path / "zh.srt"
    assert process.translate_srt(SEGMENTS, str(out)) is False
    assert "Hello" in out.read_text(encoding="utf-8")


def test_metadata_goes_through_claude_cli(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    calls = []
    reply = 'Sure: {"titles_en": ["T"], "titles_zh": ["标"]}'
    monkeypatch.setattr(claude_cli, "complete", _fake(calls, reply))
    meta = process.generate_metadata("a transcript", "vid")
    assert meta["titles_en"] == ["T"]
    assert "a transcript" in calls[0]["user"]


def test_metadata_failure_returns_empty(monkeypatch):
    def boom(*a, **k):
        raise claude_cli.ClaudeCLIError("limit")
    monkeypatch.setattr(claude_cli, "complete", boom)
    assert process.generate_metadata("x", "vid")["titles_en"] == []

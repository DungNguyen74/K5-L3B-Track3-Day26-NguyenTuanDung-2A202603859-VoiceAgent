from __future__ import annotations

import re

import pytest

from voice_agent.cli import has_video_link
from voice_agent.transcript import TranscriptLogger, read_transcript

from .conftest import ROOT

SECRET_PATTERNS = [
    # OpenAI / Anthropic. Không khớp giữa từ (vd: "task-management-...").
    re.compile(r"(?<![A-Za-z0-9_-])sk-(?!replace_me)[A-Za-z0-9_-]{20,}"),
    # Google Gemini API keys (AI Studio AIza... và Google Cloud API key AQ.Ab8...).
    re.compile(r"(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"(?<![A-Za-z0-9_-])AQ\.Ab8[0-9A-Za-z_-]{20,}"),
    # Deepgram: 40 ký tự hex đứng sau tên biến. Mã commit Git cũng dài 40 hex nên không khớp trần.
    re.compile(r"(?i)deepgram\w*\s*[=:]\s*[\"']?[0-9a-f]{40}\b"),
]


@pytest.mark.parametrize(
    "text",
    [
        "Commit: 0123456789abcdef0123456789abcdef01234567",  # mã commit Git, TEAM.md yêu cầu ghi
        "docs: task-management-and-scheduling-guide.md",
        "OPENAI_API_KEY=sk-replace_me",
    ],
)
def test_secret_patterns_ignore_harmless_text(text):
    for pattern in SECRET_PATTERNS:
        assert not pattern.search(text)


@pytest.mark.parametrize(
    "text",
    [
        "OPENAI_API_KEY=sk-proj-AbCdEf0123456789AbCdEf0123456789",
        "key sk-ant-api03-AbCdEf0123456789AbCdEf0123456789",
        "DEEPGRAM_API_KEY=0123456789abcdef0123456789abcdef01234567",
    ],
)
def test_secret_patterns_catch_real_looking_keys(text):
    assert any(pattern.search(text) for pattern in SECRET_PATTERNS)


def test_env_example_has_no_real_key():
    content = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "OPENAI_API_KEY=sk-replace_me" in content
    for pattern in SECRET_PATTERNS:
        assert not pattern.search(content)


def test_gitignore_protects_secrets_and_logs():
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in ignored
    assert "logs/*" in ignored


def test_no_secret_in_tracked_sources():
    for path in [*ROOT.glob("src/**/*.py"), *ROOT.glob("*.md"), *ROOT.glob("docs/**/*.md")]:
        text = path.read_text(encoding="utf-8")
        for pattern in SECRET_PATTERNS:
            assert not pattern.search(text), f"Có thể lộ secret trong {path}"


@pytest.mark.parametrize(
    "text",
    [
        "Video: https://drive.google.com/file/d/1AbC_dEf-123/view?usp=sharing",
        "[demo](https://drive.google.com/open?id=1AbC_dEf-123)",
    ],
)
def test_video_link_accepts_drive_file(text):
    assert has_video_link(text)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Link video: <dán link Google Drive vào đây>",
        "https://drive.google.com/file/d/<id>/view",
        "https://youtu.be/1AbC_dEf-123",
    ],
)
def test_video_link_rejects_missing_or_non_drive(text):
    assert not has_video_link(text)


def test_transcript_logger_writes_jsonl(tmp_path):
    log = TranscriptLogger("abc123", log_dir=tmp_path)
    log.write("user", "xin chào")
    log.write("assistant", "")  # bỏ qua câu rỗng
    log.write("assistant", "chào bạn", interrupted=False)
    rows = read_transcript(log.path)
    assert [r["role"] for r in rows] == ["user", "assistant"]
    assert rows[0]["text"] == "xin chào" and rows[1]["interrupted"] is False

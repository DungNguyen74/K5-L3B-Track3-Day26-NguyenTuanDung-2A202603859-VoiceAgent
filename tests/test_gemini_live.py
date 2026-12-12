"""Unit tests cho Gemini Live Speech-to-Speech (Bài nâng cao E)."""

from __future__ import annotations

import pytest

from voice_agent.config import ConfigError, load_config
from voice_agent.knowledge import KnowledgeBase
from voice_agent.prompts import build_system_prompt
from voice_agent.services import build_gemini_live
from voice_agent.tools import SEARCH_KNOWLEDGE, knowledge_tool_schema, make_knowledge_handler


def test_gemini_live_config_only_requires_gemini_key(tmp_path):
    kb = tmp_path / "kb.md"
    kb.write_text("## Câu hỏi?\nCâu trả lời.\n", encoding="utf-8")
    cfg = load_config(
        {
            "LLM_PROVIDER": "gemini_live",
            "GEMINI_API_KEY": "fake-gemini-key-for-test",
            "KNOWLEDGE_PATH": str(kb),
            "TTS_VOICE": "Aoede",
        }
    )
    cfg.validate()
    assert cfg.is_realtime is True
    assert cfg.required_providers() == {"gemini_live"}
    assert cfg.model_for("llm") == "models/gemini-4-live"
    summary = cfg.summary()
    assert summary["mode"] == "realtime (speech-to-speech)"
    assert "fake-gemini-key-for-test" not in str(summary)


def test_gemini_live_rejects_missing_key(tmp_path):
    kb = tmp_path / "kb.md"
    kb.write_text("## Câu hỏi?\nCâu trả lời.\n", encoding="utf-8")
    cfg = load_config({"LLM_PROVIDER": "gemini_live", "KNOWLEDGE_PATH": str(kb)})
    with pytest.raises(ConfigError, match="GEMINI_API_KEY"):
        cfg.validate()


def test_build_gemini_live_service_and_tool_registration(tmp_path):
    kb_path = tmp_path / "kb.md"
    kb_path.write_text("## Giờ mở cửa?\n7 giờ 30 sáng.\n", encoding="utf-8")
    cfg = load_config(
        {
            "LLM_PROVIDER": "gemini_live",
            "GEMINI_API_KEY": "fake-gemini-key-for-test",
            "KNOWLEDGE_PATH": str(kb_path),
            "TTS_VOICE": "Aoede",
        }
    )
    svc = build_gemini_live(
        cfg,
        build_system_prompt(cfg),
        tools=[knowledge_tool_schema()],
    )
    assert type(svc).__name__ == "GeminiLiveLLMService"
    assert svc._settings.vad is not None and svc._settings.vad.silence_duration_ms == 200
    kb = KnowledgeBase.from_file(cfg.knowledge_path)
    svc.register_function(SEARCH_KNOWLEDGE, make_knowledge_handler(kb, cfg))
    assert svc.has_function(SEARCH_KNOWLEDGE)

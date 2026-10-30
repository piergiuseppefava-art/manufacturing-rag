import os

import pytest
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI

from production_api.config import Settings, configure_langsmith, get_settings
from production_api.llm import build_chat_model, build_llm


def test_claude_model_uses_anthropic_without_temperature():
    llm = build_chat_model("claude-sonnet-5-5", get_settings())
    assert isinstance(llm, ChatAnthropic)
    assert llm.temperature is None
    assert llm.default_request_timeout == get_settings().llm_timeout_seconds
    assert llm.max_tokens == get_settings().llm_max_tokens
    assert llm.reasoning_effort == "medium"


def test_gpt_model_uses_openai_with_zero_temperature():
    llm = build_chat_model("gpt-4o-mini", get_settings())
    assert isinstance(llm, ChatOpenAI)
    assert llm.temperature == 0
    assert llm.request_timeout == get_settings().llm_timeout_seconds


def test_unknown_model_is_rejected():
    with pytest.raises(ValueError):
        build_chat_model("llama-3", get_settings())


def test_build_llm_falls_back_to_secondary_model():
    settings = get_settings()
    llm = build_llm(settings)
    assert llm.runnable.model == settings.primary_model
    assert [f.model_name for f in llm.fallbacks] == [settings.fallback_model]


def test_configure_langsmith_exports_settings(monkeypatch):
    # Registered with monkeypatch so the originals are restored afterwards.
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setenv("LANGSMITH_PROJECT", "x")
    monkeypatch.setenv("LANGSMITH_API_KEY", "x")
    settings = Settings(
        anthropic_api_key="a",
        openai_api_key="o",
        langsmith_tracing=True,
        langsmith_api_key="ls-key",
        langsmith_project="rag-test",
    )
    configure_langsmith(settings)
    assert os.environ["LANGSMITH_TRACING"] == "true"
    assert os.environ["LANGSMITH_PROJECT"] == "rag-test"
    assert os.environ["LANGSMITH_API_KEY"] == "ls-key"


def test_api_keys_are_not_exposed_in_repr():
    assert "test-key" not in repr(get_settings())

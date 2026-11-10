import os

import pytest
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI

from manufacturing_rag.config import Settings, configure_langsmith, get_settings
from manufacturing_rag.llm import build_chat_model


def test_claude_model_uses_anthropic_without_temperature():
    llm = build_chat_model("claude-sonnet-5-5", get_settings())
    assert isinstance(llm, ChatAnthropic)
    assert llm.temperature is None
    assert llm.default_request_timeout == get_settings().llm_timeout_seconds
    assert llm.max_tokens == get_settings().llm_max_tokens
    assert llm.reasoning_effort == "medium"


def test_fallback_is_a_claude_model_so_one_key_is_enough():
    settings = Settings(_env_file=None, anthropic_api_key="a", openai_api_key=None)

    assert isinstance(build_chat_model(settings.fallback_model, settings), ChatAnthropic)
    with pytest.raises(ValueError, match="OPENAI_API_KEY is not set"):
        build_chat_model("gpt-4o-mini", settings)


def test_gpt_model_uses_openai_with_zero_temperature():
    llm = build_chat_model("gpt-4o-mini", get_settings())
    assert isinstance(llm, ChatOpenAI)
    assert llm.temperature == 0
    assert llm.request_timeout == get_settings().llm_timeout_seconds


def test_unknown_model_is_rejected():
    with pytest.raises(ValueError):
        build_chat_model("llama-3", get_settings())


def test_effort_can_be_overridden_per_model():
    assert (
        build_chat_model("claude-haiku-5-5", get_settings(), effort="low").reasoning_effort == "low"
    )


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


@pytest.mark.parametrize(
    "app_env, hidden", [("production", "true"), ("staging", "true"), ("development", "false")]
)
def test_traces_hide_content_outside_development(monkeypatch, app_env, hidden):
    # Registered with monkeypatch so the originals are restored afterwards.
    for name in ("LANGSMITH_TRACING", "LANGSMITH_HIDE_INPUTS", "LANGSMITH_HIDE_OUTPUTS"):
        monkeypatch.setenv(name, "false")
    monkeypatch.setenv("LANGSMITH_PROJECT", "x")
    configure_langsmith(Settings(anthropic_api_key="a", openai_api_key="o", app_env=app_env))
    assert os.environ["LANGSMITH_HIDE_INPUTS"] == os.environ["LANGSMITH_HIDE_OUTPUTS"] == hidden


def test_api_keys_are_not_exposed_in_repr():
    assert "test-key" not in repr(get_settings())

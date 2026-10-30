# LLM Factory
# Every chat model in the app is built here, from Settings.

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

from production_api.config import Settings


def build_chat_model(
    model: str, settings: Settings, effort: str | None = None
) -> BaseChatModel:
    """Create a chat model for `model`, choosing the provider from its name.

    `effort` overrides settings.llm_effort for Claude models.
    """
    common = {
        "model": model,
        "timeout": settings.llm_timeout_seconds,
        "max_retries": settings.max_retries,
        "max_tokens": settings.llm_max_tokens,
    }
    if model.startswith("claude"):
        # No temperature: current Claude models reject non-default sampling values.
        return ChatAnthropic(
            api_key=settings.anthropic_api_key,
            reasoning_effort=effort or settings.llm_effort,
            **common,
        )
    if model.startswith("gpt"):
        return ChatOpenAI(api_key=settings.openai_api_key, temperature=0, **common)
    raise ValueError(f"Unsupported model: {model!r}")


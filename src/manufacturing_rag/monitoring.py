"""
Monitoring and Logging for Production
Structured logging and metrics
"""

import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime

from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest

from manufacturing_rag.security import PIIDetector

# Request reference and user, attached to every log line of that request.
# Copied into threads started with asyncio.to_thread.
request_context: ContextVar[dict] = ContextVar("request_context")


# === Structured Logging ===


class JSONFormatter(logging.Formatter):
    """Format logs as JSON for log aggregation, with personal data masked:
    logs are kept long and read by people who should not see it."""

    def __init__(self):
        super().__init__()
        self._pii = PIIDetector()

    def format(self, record):
        message = record.getMessage()
        if record.exc_info:
            message += "\n" + self.formatException(record.exc_info)
        log_obj = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "message": self._pii.mask(message),
            "module": record.module,
            "function": record.funcName,
        }
        log_obj.update(request_context.get({}))

        if hasattr(record, "extra_data"):
            log_obj.update(record.extra_data)

        return json.dumps(log_obj, ensure_ascii=False)


def setup_logging(level: str = "INFO") -> logging.Logger:
    """Setup structured JSON logging. Safe to call more than once."""

    logger = logging.getLogger("manufacturing_rag")
    logger.setLevel(level.upper())
    logger.propagate = False  # no second copy through the root logger

    if not any(isinstance(h.formatter, JSONFormatter) for h in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(JSONFormatter())
        logger.addHandler(handler)

    return logger


# === Metrics Collection ===

# USD per million tokens (input, output), list prices as of 2026-10. Override
# with MODEL_PRICES; a model without a price is counted in tokens only.
DEFAULT_MODEL_PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "gpt-4o-mini": (0.15, 0.60),
}


def model_price(
    model: str, prices: dict[str, tuple[float, float]] = DEFAULT_MODEL_PRICES
) -> tuple[float, float] | None:
    """USD per million input and output tokens, or None for an unlisted model."""
    # Responses may name a dated snapshot of a priced model.
    for name, price in prices.items():
        if model == name or model.startswith(name + "-"):
            return price
    return None


def usage_cost(
    usage_by_model: dict[str, dict], prices: dict[str, tuple[float, float]] = DEFAULT_MODEL_PRICES
) -> float | None:
    """Estimated USD for usage collected by get_usage_metadata_callback; None
    if no model in it has a listed price."""
    total, priced = 0.0, False
    for model, usage in usage_by_model.items():
        price = model_price(model, prices)
        if price is not None:
            priced = True
            total += (
                usage.get("input_tokens", 0) * price[0] + usage.get("output_tokens", 0) * price[1]
            ) / 1_000_000
    return total if priced else None


class MetricsCollector:
    """Prometheus metrics: outcomes, latency, tokens and estimated cost."""

    def __init__(self, prices: dict[str, tuple[float, float]] | None = None):
        self.prices = DEFAULT_MODEL_PRICES if prices is None else prices
        self.registry = CollectorRegistry()  # own registry: no clash between instances
        self.requests = Counter(
            "manufacturing_rag_requests",
            "Chat requests by outcome",
            ["status", "cached"],
            registry=self.registry,
        )
        self.duration = Histogram(
            "manufacturing_rag_request_duration_seconds",
            "Chat request duration",
            buckets=(0.1, 0.5, 1, 2, 3, 5, 8, 13, 20, 30),
            registry=self.registry,
        )
        self.tokens = Counter(
            "manufacturing_rag_llm_tokens",
            "LLM tokens used",
            ["model", "type"],
            registry=self.registry,
        )
        self.cost = Counter(
            "manufacturing_rag_llm_cost_usd",
            "Estimated LLM cost from list prices",
            ["model"],
            registry=self.registry,
        )

    def record_request(self, status: str, duration_seconds: float, cached: bool = False) -> None:
        """status: an answer status, "blocked", "busy" or "error"."""
        self.requests.labels(status=status, cached=str(cached).lower()).inc()
        self.duration.observe(duration_seconds)

    def record_usage(self, usage_by_model: dict[str, dict]) -> None:
        """Token usage as collected by LangChain's get_usage_metadata_callback."""
        for model, usage in usage_by_model.items():
            input_tokens = usage.get("input_tokens", 0)
            output_tokens = usage.get("output_tokens", 0)
            self.tokens.labels(model=model, type="input").inc(input_tokens)
            self.tokens.labels(model=model, type="output").inc(output_tokens)
            price = self._price(model)
            if price is not None:
                self.cost.labels(model=model).inc(
                    (input_tokens * price[0] + output_tokens * price[1]) / 1_000_000
                )

    def _price(self, model: str) -> tuple[float, float] | None:
        return model_price(model, self.prices)

    def render(self) -> bytes:
        """Prometheus text exposition format."""
        return generate_latest(self.registry)

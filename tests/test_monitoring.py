import json
import logging

import pytest

from manufacturing_rag.monitoring import JSONFormatter, request_context, setup_logging


@pytest.fixture
def app_logger():
    logger = logging.getLogger("manufacturing_rag")
    saved = (logger.level, list(logger.handlers), logger.propagate)
    logger.handlers = []
    yield logger
    logger.level, logger.handlers, logger.propagate = saved[0], saved[1], saved[2]


def record(message, level=logging.INFO, exc_info=None):
    return logging.LogRecord("manufacturing_rag", level, __file__, 1, message, None, exc_info)


def test_setup_twice_keeps_one_handler(app_logger):
    setup_logging()
    setup_logging()
    # Counts our handlers only: pytest adds its own capture handlers.
    ours = [h for h in app_logger.handlers if isinstance(h.formatter, JSONFormatter)]
    assert len(ours) == 1
    assert app_logger.propagate is False  # no duplicate line through the root logger


def test_level_comes_from_settings(app_logger):
    assert setup_logging("warning").level == logging.WARNING


def test_personal_data_is_masked_in_logs():
    line = json.loads(JSONFormatter().format(record("Blocked: user wrote mario@azienda.it")))
    assert line["message"] == "Blocked: user wrote [EMAIL REDACTED]"


def test_request_reference_and_user_on_every_line():
    token = request_context.set({"reference": "abc123", "user_id": "u1"})
    try:
        line = json.loads(JSONFormatter().format(record("Answer unverified")))
    finally:
        request_context.reset(token)
    assert (line["reference"], line["user_id"]) == ("abc123", "u1")


def test_timestamp_is_when_the_event_happened():
    entry = record("x")
    entry.created = 0
    assert json.loads(JSONFormatter().format(entry))["timestamp"] == "1970-01-01T00:00:00+00:00"


def test_exceptions_are_included_and_masked():
    try:
        raise RuntimeError("cannot reach mario@azienda.it")
    except RuntimeError:
        import sys

        line = json.loads(JSONFormatter().format(record("failed", logging.ERROR, sys.exc_info())))
    assert "RuntimeError: cannot reach [EMAIL REDACTED]" in line["message"]


# === Metrics ===

from manufacturing_rag.monitoring import MetricsCollector  # noqa: E402


def sample(metrics, name, **labels):
    value = metrics.registry.get_sample_value(name, labels)
    return 0.0 if value is None else value


def test_requests_are_counted_by_outcome():
    metrics = MetricsCollector()
    metrics.record_request("answered", 2.1)
    metrics.record_request("answered", 0.01, cached=True)
    metrics.record_request("unverified", 3.0)

    assert (
        sample(metrics, "manufacturing_rag_requests_total", status="answered", cached="false") == 1
    )
    assert (
        sample(metrics, "manufacturing_rag_requests_total", status="answered", cached="true") == 1
    )
    assert (
        sample(metrics, "manufacturing_rag_requests_total", status="unverified", cached="false")
        == 1
    )
    assert sample(metrics, "manufacturing_rag_request_duration_seconds_count") == 3


def test_tokens_and_cost_per_model():
    metrics = MetricsCollector()
    metrics.record_usage(
        {
            "claude-sonnet-5-5": {"input_tokens": 1_000_000, "output_tokens": 100_000},
            "claude-haiku-5-5": {"input_tokens": 200_000, "output_tokens": 0},
        }
    )
    assert (
        sample(
            metrics, "manufacturing_rag_llm_tokens_total", model="claude-sonnet-5-5", type="input"
        )
        == 1_000_000
    )
    assert sample(
        metrics, "manufacturing_rag_llm_cost_usd_total", model="claude-sonnet-5-5"
    ) == pytest.approx(3.00)
    assert sample(
        metrics, "manufacturing_rag_llm_cost_usd_total", model="claude-haiku-5-5"
    ) == pytest.approx(0.02)


def test_dated_snapshot_uses_the_model_price():
    metrics = MetricsCollector({"gpt-4o-mini": (0.15, 0.60)})
    metrics.record_usage(
        {"gpt-4o-mini-2024-07-18": {"input_tokens": 1_000_000, "output_tokens": 0}}
    )
    assert sample(
        metrics, "manufacturing_rag_llm_cost_usd_total", model="gpt-4o-mini-2024-07-18"
    ) == pytest.approx(0.15)


def test_unpriced_model_is_counted_in_tokens_only():
    metrics = MetricsCollector({})
    metrics.record_usage({"local-model": {"input_tokens": 10, "output_tokens": 5}})
    assert (
        sample(metrics, "manufacturing_rag_llm_tokens_total", model="local-model", type="output")
        == 5
    )
    assert b"manufacturing_rag_llm_cost_usd_total{" not in metrics.render()


def test_prices_can_be_set_from_the_environment(monkeypatch):
    from manufacturing_rag.config import Settings

    monkeypatch.setenv("MODEL_PRICES", '{"claude-sonnet-5-5": [3, 15]}')
    assert Settings().model_prices == {"claude-sonnet-5-5": (3.0, 15.0)}

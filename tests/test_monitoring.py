import json
import logging

import pytest

from production_api.monitoring import JSONFormatter, request_context, setup_logging


@pytest.fixture
def app_logger():
    logger = logging.getLogger("production_api")
    saved = (logger.level, list(logger.handlers), logger.propagate)
    logger.handlers = []
    yield logger
    logger.level, logger.handlers, logger.propagate = saved[0], saved[1], saved[2]


def record(message, level=logging.INFO, exc_info=None):
    return logging.LogRecord("production_api", level, __file__, 1, message, None, exc_info)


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

import pytest
from fastapi.testclient import TestClient

from production_api import main
from production_api.cache import ResponseCache
from production_api.monitoring import MetricsCollector


class FakePipeline:
    def __init__(self, result=None, error=None):
        self.result = result or {
            "blocked": False,
            "output": "risposta",
            "model_used": "fake-model",
            "security_notes": [],
        }
        self.error = error
        self.calls = []

    async def process(self, text):
        self.calls.append(text)
        if self.error:
            raise self.error
        return self.result


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "cache", ResponseCache(ttl_seconds=60))
    monkeypatch.setattr(main, "metrics", MetricsCollector())
    main.limiter.reset()
    # raise_server_exceptions=False so the app's 500 handler is exercised.
    with TestClient(main.app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def fake_pipeline(client, monkeypatch):
    fake = FakePipeline()
    monkeypatch.setattr(main, "pipeline", fake)
    return fake


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["checks"] == {"pipeline": "ready"}


def test_chat_returns_pipeline_output(client, fake_pipeline):
    response = client.post("/chat", json={"message": "Domanda"})
    assert response.status_code == 200
    body = response.json()
    assert body["response"] == "risposta"
    assert body["model_used"] == "fake-model"
    assert body["cached"] is False


def test_repeated_question_is_served_from_cache(client, fake_pipeline):
    client.post("/chat", json={"message": "Domanda"})
    response = client.post("/chat", json={"message": "domanda "})
    assert response.json()["cached"] is True
    assert len(fake_pipeline.calls) == 1


def test_blocked_request_returns_400(client, fake_pipeline):
    fake_pipeline.result = {
        "blocked": True,
        "output": None,
        "model_used": None,
        "security_notes": ["Input blocked"],
    }
    response = client.post("/chat", json={"message": "Domanda"})
    assert response.status_code == 400


def test_empty_message_is_rejected(client, fake_pipeline):
    response = client.post("/chat", json={"message": ""})
    assert response.status_code == 422
    assert fake_pipeline.calls == []


def test_unhandled_error_returns_500_with_request_id(client, fake_pipeline):
    fake_pipeline.error = RuntimeError("boom")
    response = client.post("/chat", json={"message": "Domanda"})
    assert response.status_code == 500
    body = response.json()
    assert body["error"] == "internal_error"
    assert body["request_id"]


def test_rate_limit_returns_429(client, fake_pipeline):
    statuses = [
        client.post("/chat", json={"message": f"Domanda {i}"}).status_code
        for i in range(6)
    ]
    assert statuses == [200] * 5 + [429]


def test_metrics_count_requests(client, fake_pipeline):
    client.post("/chat", json={"message": "Domanda"})
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.json()["total_requests"] == 1

import pytest
from fastapi.testclient import TestClient

from production_api import main
from production_api.answering.generator import Citation, GeneratedAnswer
from production_api.cache import ResponseCache
from production_api.monitoring import MetricsCollector
from production_api.rag import RagResult
from production_api.retrieval.search import Passage
from production_api.security import GuardUnavailable

PASSAGE = Passage(
    chunk_id=1, document_id=1, title="Manuale pressa 3", doc_code="SOP-012", revision="C",
    source_id="/srv/documenti/Riservato/SOP-012_rev C.pdf", source_url=None,
    section="5 Coppie di serraggio", page_start=2, page_end=2, content="| M10 | 49 |", score=0.1,
)
ANSWERED = GeneratedAnswer("answered", "49 Nm [1].", [Citation(1, PASSAGE)], "claude-sonnet-5-5")


class FakeRag:
    def __init__(self, answer=ANSWERED, blocked=False, error=None):
        self.answer = answer
        self.blocked = blocked
        self.error = error
        self.calls = []
        self.version = "1:t0"
        self.closed = False

    async def ask(self, question, user_level):
        self.calls.append((question, user_level))
        if self.error:
            raise self.error
        if self.blocked:
            return RagResult(True, None, ["Input blocked: pattern"])
        return RagResult(False, self.answer)

    async def index_version(self):
        return self.version

    async def ping(self):
        pass

    def close(self):
        self.closed = True


@pytest.fixture
def rag():
    return FakeRag()


@pytest.fixture
def client(monkeypatch, rag):
    monkeypatch.setattr(main, "build_rag_service", lambda settings: rag)
    monkeypatch.setattr(main, "cache", ResponseCache(ttl_seconds=60))
    monkeypatch.setattr(main, "metrics", MetricsCollector())
    main.app.dependency_overrides[main.get_user_level] = lambda: 1
    main.limiter.reset()
    # raise_server_exceptions=False so the app's 500 handler is exercised.
    with TestClient(main.app, raise_server_exceptions=False) as c:
        yield c
    main.app.dependency_overrides.clear()


def ask(client, message="Coppia della vite M10?"):
    return client.post("/chat", json={"message": message})


# === Answers ===


def test_answer_with_sources(client, rag):
    body = ask(client).json()

    assert body["response"] == "49 Nm [1]."
    assert body["status"] == "answered"
    assert body["model_used"] == "claude-sonnet-5-5"
    assert body["sources"] == [{
        "number": 1, "title": "Manuale pressa 3", "doc_code": "SOP-012", "revision": "C",
        "section": "5 Coppie di serraggio", "page_start": 2, "page_end": 2,
        "file": "SOP-012_rev C.pdf", "url": None,
    }]
    assert rag.calls == [("Coppia della vite M10?", 1)]


def test_server_paths_are_not_exposed(client):
    assert "/srv/documenti" not in ask(client).text


@pytest.mark.parametrize("status", ["not_found", "unverified", "refused", "failed"])
def test_other_outcomes_are_returned_with_their_status(client, rag, status):
    rag.answer = GeneratedAnswer(status, "Messaggio.", [])
    response = ask(client)

    assert response.status_code == 200
    assert response.json()["status"] == status


def test_blocked_request_returns_400(client, rag):
    rag.blocked = True
    assert ask(client).status_code == 400


def test_guard_unavailable_returns_503(client, rag):
    rag.error = GuardUnavailable("timeout")
    assert ask(client).status_code == 503


def test_unhandled_error_returns_500_with_request_id(client, rag):
    rag.error = RuntimeError("boom")
    response = ask(client)

    assert response.status_code == 500
    assert response.json()["error"] == "internal_error"
    assert response.json()["request_id"]


def test_empty_message_is_rejected(client, rag):
    assert client.post("/chat", json={"message": ""}).status_code == 422
    assert rag.calls == []


# === Cache ===


def test_repeated_question_is_served_from_cache(client, rag):
    ask(client, "Coppia M10?")
    second = ask(client, "coppia m10? ").json()

    assert second["cached"] is True
    assert second["sources"][0]["doc_code"] == "SOP-012"
    assert len(rag.calls) == 1


def test_cache_is_separate_per_access_level(client, rag):
    ask(client)
    main.app.dependency_overrides[main.get_user_level] = lambda: 2
    second = ask(client).json()

    assert second["cached"] is False
    assert rag.calls == [("Coppia della vite M10?", 1), ("Coppia della vite M10?", 2)]


def test_cache_is_invalidated_when_documents_change(client, rag):
    ask(client)
    rag.version = "2:t1"

    assert ask(client).json()["cached"] is False
    assert len(rag.calls) == 2


@pytest.mark.parametrize("status", ["unverified", "refused", "failed"])
def test_incomplete_outcomes_are_not_cached(client, rag, status):
    rag.answer = GeneratedAnswer(status, "Messaggio.", [])
    ask(client)
    ask(client)

    assert len(rag.calls) == 2


# === User level placeholder ===


def test_production_refuses_until_authentication_exists(client, rag, monkeypatch):
    main.app.dependency_overrides.clear()
    monkeypatch.setattr(main.settings, "app_env", "production")
    monkeypatch.setattr(main.settings, "dev_user_level", 3)
    response = ask(client)

    assert response.status_code == 503
    assert response.json()["detail"] == "Authentication is not configured"
    assert rag.calls == []


def test_development_uses_dev_user_level(client, rag, monkeypatch):
    main.app.dependency_overrides.clear()
    monkeypatch.setattr(main.settings, "dev_user_level", 2)
    ask(client)

    assert rag.calls[0][1] == 2


def test_missing_dev_user_level_refuses(client, rag, monkeypatch):
    main.app.dependency_overrides.clear()
    monkeypatch.setattr(main.settings, "dev_user_level", None)

    assert ask(client).status_code == 503
    assert rag.calls == []


# === Service availability ===


def test_health(client):
    body = client.get("/health").json()

    assert body["status"] == "healthy"
    assert body["checks"] == {"rag": "ready", "database": "ok"}


def test_without_database_chat_is_unavailable(monkeypatch):
    monkeypatch.setattr(main, "build_rag_service", lambda settings: None)
    main.app.dependency_overrides[main.get_user_level] = lambda: 1
    try:
        with TestClient(main.app) as c:
            assert c.get("/health").json()["status"] == "degraded"
            assert ask(c).status_code == 503
    finally:
        main.app.dependency_overrides.clear()


def test_service_is_closed_on_shutdown(monkeypatch):
    rag = FakeRag()
    monkeypatch.setattr(main, "build_rag_service", lambda settings: rag)
    with TestClient(main.app):
        assert not rag.closed
    assert rag.closed


def test_rate_limit_returns_429(client):
    statuses = [ask(client, f"Domanda {i}").status_code for i in range(6)]
    assert statuses == [200] * 5 + [429]


def test_metrics_count_requests(client):
    ask(client)
    assert client.get("/metrics").json()["total_requests"] == 1

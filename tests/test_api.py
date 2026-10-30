import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from production_api import main
from production_api.answering.generator import Citation, GeneratedAnswer
from production_api.auth import User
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


class FakeAudit:
    def __init__(self, error=None):
        self.entries = []
        self.error = error

    def record(self, entry):
        if self.error:
            raise self.error
        self.entries.append(entry)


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
def audit():
    return FakeAudit()


@pytest.fixture
def client(monkeypatch, rag, audit):
    monkeypatch.setattr(main, "build_rag_service", lambda settings: rag)
    monkeypatch.setattr(main, "build_authenticator", lambda settings, rag: None)
    monkeypatch.setattr(main, "build_audit_log", lambda rag: audit)
    monkeypatch.setattr(main, "cache", ResponseCache(ttl_seconds=60))
    monkeypatch.setattr(main, "metrics", MetricsCollector())
    main.app.dependency_overrides[main.current_user] = lambda: User("u1", None, 1)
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


def test_blocked_request_returns_400_without_the_reason(client, rag):
    rag.blocked = True
    response = ask(client)

    assert response.status_code == 400
    assert response.json()["detail"].startswith("Request blocked by security checks (reference ")
    assert "pattern" not in response.text  # which rule fired stays in the log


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
    main.app.dependency_overrides[main.current_user] = lambda: User("u2", None, 2)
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


# === Service availability ===


def test_health(client):
    body = client.get("/health").json()

    assert body["status"] == "healthy"
    assert body["checks"] == {"rag": "ready", "database": "ok"}


def test_without_database_chat_is_unavailable(monkeypatch):
    monkeypatch.setattr(main, "build_rag_service", lambda settings: None)
    monkeypatch.setattr(main, "build_authenticator", lambda settings, rag: None)
    monkeypatch.setattr(main, "build_audit_log", lambda rag: None)
    main.app.dependency_overrides[main.current_user] = lambda: User("u1", None, 1)
    try:
        with TestClient(main.app) as c:
            assert c.get("/health").json()["status"] == "degraded"
            assert ask(c).status_code == 503
    finally:
        main.app.dependency_overrides.clear()


def test_service_is_closed_on_shutdown(monkeypatch):
    rag = FakeRag()
    monkeypatch.setattr(main, "build_rag_service", lambda settings: rag)
    monkeypatch.setattr(main, "build_authenticator", lambda settings, rag: None)
    monkeypatch.setattr(main, "build_audit_log", lambda rag: None)
    with TestClient(main.app):
        assert not rag.closed
    assert rag.closed


def test_rate_limit_returns_429(client):
    statuses = [ask(client, f"Domanda {i}").status_code for i in range(6)]
    assert statuses == [200] * 5 + [429]


def test_metrics_count_requests(client, monkeypatch):
    monkeypatch.setattr(main.settings, "metrics_token", SecretStr("m-token"))
    ask(client)
    response = client.get("/metrics", headers={"Authorization": "Bearer m-token"})
    assert response.json()["total_requests"] == 1


def test_metrics_disabled_without_token_setting(client, monkeypatch):
    monkeypatch.setattr(main.settings, "metrics_token", None)
    assert client.get("/metrics").status_code == 404


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}])
def test_metrics_require_the_token(client, monkeypatch, headers):
    monkeypatch.setattr(main.settings, "metrics_token", SecretStr("m-token"))
    assert client.get("/metrics", headers=headers).status_code == 401


# === Audit log ===


def test_answer_is_recorded_with_its_reference(client, audit):
    body = ask(client).json()

    [entry] = audit.entries
    assert entry.reference == body["reference"]
    assert (entry.user_id, entry.user_level, entry.question) == ("u1", 1, "Coppia della vite M10?")
    assert (entry.status, entry.answer, entry.model_used, entry.cached) == (
        "answered", "49 Nm [1].", "claude-sonnet-5-5", False)
    assert entry.sources[0]["doc_code"] == "SOP-012"


def test_cached_answer_is_recorded_too(client, audit):
    ask(client)
    second = ask(client).json()

    assert [e.cached for e in audit.entries] == [False, True]
    assert audit.entries[1].reference == second["reference"] != audit.entries[0].reference


def test_blocked_question_is_recorded_with_the_reason(client, rag, audit):
    rag.blocked = True
    response = ask(client)

    [entry] = audit.entries
    assert entry.status == "blocked"
    assert entry.detail == "Input blocked: pattern"  # the reason the caller does not see
    assert entry.reference in response.json()["detail"]


def test_withheld_answer_is_recorded_with_why(client, rag, audit):
    rag.answer = GeneratedAnswer("unverified", "Non verificata.", [], "m", "numbers not in cited passages: ['52']")
    ask(client)

    assert audit.entries[0].detail == "numbers not in cited passages: ['52']"


def test_audit_failure_does_not_break_the_answer(client, audit):
    audit.error = RuntimeError("database down")
    response = ask(client)

    assert response.status_code == 200
    assert response.json()["status"] == "answered"

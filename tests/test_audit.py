import psycopg
import pytest

from manufacturing_rag.audit import AuditEntry, AuditLog, purge, recent
from manufacturing_rag.db.connection import create_pool


@pytest.fixture
def audit_log(conn, db_uri):
    pool = create_pool(db_uri, max_size=1)
    yield AuditLog(pool)
    pool.close()


def entry(**fields):
    values = (
        dict(
            reference="ref1", user_id="u1", user_level=2, question="Coppia M10?", status="answered"
        )
        | fields
    )
    return AuditEntry(**values)


def test_entry_is_written(conn, audit_log):
    audit_log.record(
        entry(
            answer="49 Nm [1].",
            model_used="claude-sonnet-5-5",
            latency_ms=1234.6,
            sources=[{"number": 1, "doc_code": "SOP-012", "revision": "C", "page_start": 2}],
        )
    )
    row = conn.execute(
        "select reference, user_id, user_level, question, status, answer, sources,"
        " model_used, cached, latency_ms from query_log"
    ).fetchone()
    assert row == (
        "ref1",
        "u1",
        2,
        "Coppia M10?",
        "answered",
        "49 Nm [1].",
        [{"number": 1, "doc_code": "SOP-012", "revision": "C", "page_start": 2}],
        "claude-sonnet-5-5",
        False,
        1235,
    )


def test_personal_data_is_masked_before_writing(conn, audit_log):
    audit_log.record(
        entry(
            question="Sono mario.rossi@azienda.it, CF RSSMRA85T10A562S: cosa devo fare?",
            answer="Chiamare il tel. 0521 123456 [1].",
            detail="Guard blocked: user wrote mario.rossi@azienda.it",
        )
    )
    question, answer, detail = conn.execute(
        "select question, answer, detail from query_log"
    ).fetchone()
    assert question == "Sono [EMAIL REDACTED], CF [CF REDACTED]: cosa devo fare?"
    assert answer == "Chiamare il tel. [PHONE REDACTED] [1]."
    assert detail == "Guard blocked: user wrote [EMAIL REDACTED]"


def test_blocked_entry_has_no_answer(conn, audit_log):
    audit_log.record(entry(status="blocked", detail="Input blocked: pattern"))
    assert conn.execute("select answer, sources from query_log").fetchone() == (None, [])


def test_unknown_status_is_rejected(audit_log):
    with pytest.raises(psycopg.errors.CheckViolation):
        audit_log.record(entry(status="maybe"))


def test_purge_deletes_only_entries_past_retention(conn, audit_log):
    audit_log.record(entry(reference="old"))
    audit_log.record(entry(reference="new"))
    conn.execute(
        "update query_log set asked_at = now() - interval '400 days' where reference = 'old'"
    )

    assert purge(conn, 365) == 1
    assert [row[0] for row in recent(conn)] == ["new"]


def test_recent_by_reference(conn, audit_log):
    audit_log.record(entry(reference="aaa"))
    audit_log.record(entry(reference="bbb"))
    assert [row[0] for row in recent(conn, reference="aaa")] == ["aaa"]


def test_query_log_has_rls(conn):
    assert conn.execute(
        "select relrowsecurity from pg_class where oid = 'rag.query_log'::regclass"
    ).fetchone() == (True,)


def test_api_writes_to_the_real_audit_log(conn, db_uri, monkeypatch):
    from fastapi.testclient import TestClient

    from manufacturing_rag import main
    from manufacturing_rag.auth import User
    from manufacturing_rag.cache import ResponseCache
    from tests.test_api import FakeRag

    pool = create_pool(db_uri, max_size=1)
    monkeypatch.setattr(main, "build_rag_service", lambda settings: FakeRag())
    monkeypatch.setattr(main, "build_authenticator", lambda settings, rag: None)
    monkeypatch.setattr(main, "build_audit_log", lambda rag: AuditLog(pool))
    monkeypatch.setattr(main, "cache", ResponseCache(ttl_seconds=60))
    main.app.dependency_overrides[main.current_user] = lambda: User("u7", "x@azienda.it", 3)
    main.limiter.reset()
    try:
        with TestClient(main.app) as client:
            reference = client.post("/chat", json={"message": "Coppia M10?"}).json()["reference"]
    finally:
        main.app.dependency_overrides.clear()
        pool.close()

    row = conn.execute(
        "select user_id, user_level, status from query_log where reference = %s", (reference,)
    ).fetchone()
    assert row == ("u7", 3, "answered")


# === Conversations ===


def test_turns_are_read_back_for_their_own_user_and_thread(conn, audit_log):
    audit_log.record(entry(user_id="u1", thread_id="t1", question="Peso DX400?", answer="7.800 kg"))
    audit_log.record(entry(user_id="u1", thread_id="t2", question="Altra chat?", answer="Sì"))
    # Same thread id, another user (perhaps a higher level): never read back.
    audit_log.record(
        entry(user_id="u3", user_level=3, thread_id="t1", question="Ticket?", answer="48 ore")
    )

    turns = audit_log.recent_turns("u1", "t1", 3)

    assert [(t.question, t.answer) for t in turns] == [("Peso DX400?", "7.800 kg")]


def test_last_turns_oldest_first_by_what_was_understood(conn, audit_log):
    for i in range(5):
        audit_log.record(entry(thread_id="t", question=f"q{i}", answer=f"a{i}"))
    audit_log.record(
        entry(thread_id="t", question="e il DX600?", interpreted_as="Peso DX600?", answer="a5")
    )

    turns = audit_log.recent_turns("u1", "t", 3)

    assert [t.question for t in turns] == ["q3", "q4", "Peso DX600?"]


@pytest.mark.parametrize("status", ["blocked", "failed", "refused", "unverified"])
def test_turns_without_a_usable_answer_are_not_read_back(conn, audit_log, status):
    audit_log.record(
        entry(thread_id="t", status=status, answer="Messaggio" if status != "blocked" else None)
    )

    assert audit_log.recent_turns("u1", "t", 3) == []


def test_interpreted_question_is_masked_like_the_question(conn, audit_log):
    audit_log.record(
        entry(thread_id="t", answer="ok", interpreted_as="Scrivere a mario@azienda.it?")
    )

    stored = conn.execute("select thread_id, interpreted_as from query_log").fetchone()
    assert stored == ("t", "Scrivere a [EMAIL REDACTED]?")

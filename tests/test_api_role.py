"""The API's own database role (0012_api_role.sql): it does everything
answering needs, through the level roles for documents, and cannot change
documents, access levels or the audit log it has written."""

import psycopg
import pytest

from manufacturing_rag.audit import AuditEntry, AuditLog
from manufacturing_rag.auth import AccessLevels
from manufacturing_rag.db.connection import connect, create_pool, excess_privileges
from manufacturing_rag.db.migrate import apply_migrations
from manufacturing_rag.ingestion.parsing import Chunk
from manufacturing_rag.ingestion.store import DocumentVersion, save_version
from manufacturing_rag.retrieval.search import Retriever
from tests.fakes import ConstantEmbedder

USER = "00000000-0000-0000-0000-000000000001"


@pytest.fixture
def api_uri(db_uri):
    """The test database with two documents and one user, and a connection
    string as rag_api (local trust login: no password needed)."""
    apply_migrations(db_uri)
    embedder = ConstantEmbedder()
    with connect(db_uri) as owner:
        owner.execute("alter role rag_api login")
        for name, levels in [("manuale", [1]), ("direzione", [])]:
            save_version(
                owner,
                DocumentVersion("filesystem", f"/docs/{name}.md", name, name, levels),
                [Chunk(f"documento {name}", None, None, None, 1)],
                embedder.embed_documents([name]),
                embedder.model_name,
            )
        owner.execute(
            "insert into user_access (user_id, level, granted_by) values (%s, 1, 'test')", (USER,)
        )
    return psycopg.conninfo.make_conninfo(db_uri, user="rag_api")


@pytest.fixture
def api(api_uri):
    with connect(api_uri) as conn:
        assert conn.execute("select current_user").fetchone() == ("rag_api",)
        yield conn


def test_reads_levels_and_index_version(api_uri, api):
    pool = create_pool(api_uri)
    try:
        assert AccessLevels(pool).level_of(USER) == 1
    finally:
        pool.close()
    assert api.execute("select version from index_version").fetchone()[0] >= 0


def test_searches_through_the_level_roles(api):
    passages = Retriever(api, ConstantEmbedder(), top_k=10).search("documento", 1)
    assert {p.title for p in passages} == {"manuale"}


def test_writes_and_reads_back_the_audit_log(api_uri):
    pool = create_pool(api_uri)
    try:
        log = AuditLog(pool)
        log.record(AuditEntry("ref1", USER, 1, "domanda", "answered", "risposta", thread_id="t"))
        assert [t.question for t in log.recent_turns(USER, "t", 3)] == ["domanda"]
    finally:
        pool.close()


@pytest.mark.parametrize(
    "statement",
    [
        "select * from documents",  # only through a level role
        "select * from chunks",
        "update user_access set level = 3",
        "insert into user_access (user_id, level, granted_by)"
        " values ('00000000-0000-0000-0000-000000000002', 3, 'x')",
        "delete from user_access",
        "select * from access_log",
        "update query_log set answer = 'x'",
        "delete from query_log",
        "update index_version set version = 0",
        "insert into documents (source, source_id, title, content_hash)"
        " values ('x', 'x', 'x', 'x')",
    ],
)
def test_cannot_go_beyond_answering(api, statement):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        api.execute(statement)


def test_excess_privileges(conn, api):
    assert excess_privileges(conn) == ["documents", "chunks", "user_access"]  # the owner
    assert excess_privileges(api) == []


# === Start-up: which role the API accepts ===


def settings_for(env, api_db_url=None):
    from manufacturing_rag.config import Settings

    return Settings(
        anthropic_api_key="test-key",
        app_env=env,
        supabase_db_url="postgresql://owner@localhost/db",
        api_db_url=api_db_url,
    )


class Service:
    def __init__(self, pool):
        self.pool = pool
        self.closed = False

    def close(self):
        self.closed = True


@pytest.fixture
def warnings(monkeypatch):
    from manufacturing_rag import main

    logged = []
    monkeypatch.setattr(main.logger, "warning", lambda message, *a, **k: logged.append(message))
    return logged


def test_production_without_api_db_url_does_not_start(monkeypatch):
    from manufacturing_rag import main

    def no_models(*args):
        raise AssertionError("must refuse before loading the models")

    monkeypatch.setattr(main.RagService, "from_settings", no_models)
    monkeypatch.setattr(main, "settings", settings_for("production"))
    with pytest.raises(main.UnsafeDatabaseRole, match="API_DB_URL"):
        main.build_rag_service(main.settings)
    # The application itself does not start.
    from fastapi.testclient import TestClient

    with pytest.raises(main.UnsafeDatabaseRole), TestClient(main.app):
        pass


def test_production_refuses_an_api_db_url_with_the_owner_role(db_uri, conn, monkeypatch):
    from manufacturing_rag import main

    pool = create_pool(db_uri)  # the owner
    service = Service(pool)
    monkeypatch.setattr(main.RagService, "from_settings", lambda settings, url: service)
    try:
        with pytest.raises(main.UnsafeDatabaseRole, match="documents, chunks, user_access"):
            main.build_rag_service(settings_for("production", db_uri))
    finally:
        pool.close()
    assert service.closed


def test_production_starts_as_rag_api(api_uri, monkeypatch, warnings):
    from manufacturing_rag import main

    pool = create_pool(api_uri)
    service = Service(pool)
    monkeypatch.setattr(main.RagService, "from_settings", lambda settings, url: service)
    try:
        assert main.build_rag_service(settings_for("production", api_uri)) is service
    finally:
        pool.close()
    assert warnings == []


def test_development_starts_as_the_owner_with_warnings(db_uri, conn, monkeypatch, warnings):
    from manufacturing_rag import main

    pool = create_pool(db_uri)
    service = Service(pool)
    monkeypatch.setattr(main.RagService, "from_settings", lambda settings, url: service)
    try:
        assert main.build_rag_service(settings_for("development")) is service
    finally:
        pool.close()
    assert len(warnings) == 2
    assert "API_DB_URL is not set" in warnings[0]
    assert "can change documents, chunks, user_access" in warnings[1]


class BrokenPool:
    """A pool whose connections cannot run the privilege check."""

    def connection(self):
        raise psycopg.OperationalError("connection refused")


def test_production_does_not_start_when_the_role_cannot_be_checked(monkeypatch):
    from manufacturing_rag import main

    service = Service(BrokenPool())
    monkeypatch.setattr(main.RagService, "from_settings", lambda settings, url: service)
    with pytest.raises(main.UnsafeDatabaseRole, match="could not check"):
        main.build_rag_service(settings_for("production", "postgresql://rag_api@db/postgres"))
    assert service.closed


def test_development_starts_when_the_role_cannot_be_checked(monkeypatch, warnings):
    from manufacturing_rag import main

    service = Service(BrokenPool())
    monkeypatch.setattr(main.RagService, "from_settings", lambda settings, url: service)
    assert main.build_rag_service(settings_for("development", "postgresql://x@db/p")) is service
    assert any("could not check" in message for message in warnings)

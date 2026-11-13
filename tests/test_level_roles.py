"""The database itself limits each access level (0008_level_roles.sql): even a
query without the can_read() filter returns only rows that level may read."""

import psycopg
import pytest

from manufacturing_rag.db.connection import as_level
from manufacturing_rag.ingestion.parsing import Chunk
from manufacturing_rag.ingestion.store import DocumentVersion, save_version
from manufacturing_rag.ingestion.tabular import Column, Table
from manufacturing_rag.retrieval import search
from manufacturing_rag.retrieval.search import Retriever
from manufacturing_rag.retrieval.tables import Calculation, calculate
from tests.fakes import ConstantEmbedder

VISIBLE = {
    1: {"manuale", "comune"},
    2: {"ricambi", "comune"},
    3: {"manuale", "ricambi", "comune", "direzione"},
}


@pytest.fixture
def documents(conn):
    embedder = ConstantEmbedder()
    for name, levels in [
        ("manuale", [1]),
        ("ricambi", [2]),
        ("comune", [1, 2]),
        ("direzione", []),
    ]:
        text = f"documento {name}"
        table = Table(name, (Column("codice", "TEXT"),), [(2, {"codice": name})])
        save_version(
            conn,
            DocumentVersion("filesystem", f"/docs/{name}.csv", name, name, levels),
            [Chunk(text, None, None, None, 2)],
            embedder.embed_documents([text]),
            embedder.model_name,
            table,
        )
    return embedder


@pytest.mark.parametrize("level", [1, 2, 3])
def test_queries_without_any_filter_see_only_the_level(conn, documents, level):
    with as_level(conn, level):
        assert {r[0] for r in conn.execute("select title from documents")} == VISIBLE[level]
        assert {r[0] for r in conn.execute("select content from chunks")} == {
            f"documento {name}" for name in VISIBLE[level]
        }
        assert {r[0] for r in conn.execute("select name from data_tables")} == VISIBLE[level]
        assert {r[0] for r in conn.execute("select cells->>'codice' from data_rows")} == VISIBLE[
            level
        ]


def test_search_without_its_level_filter_still_leaks_nothing(conn, documents, monkeypatch):
    """A future query that forgets can_read() is stopped by the database."""
    broken = search._SEARCH_SQL.replace(
        "and can_read(d.allowed_levels, %(user_level)s::smallint)", ""
    )
    assert broken != search._SEARCH_SQL
    monkeypatch.setattr(search, "_SEARCH_SQL", broken)

    passages = Retriever(conn, documents, top_k=50).search("documento", 1)

    assert {p.title for p in passages} == VISIBLE[1]


@pytest.mark.parametrize(
    "statement",
    [
        "insert into documents (source, source_id, title, content_hash)"
        " values ('x', 'x', 'x', 'x')",
        "update documents set allowed_levels = '{1,2}'",
        "delete from chunks",
        "update data_rows set cells = '{}'",
    ],
)
def test_levels_cannot_write(conn, documents, statement):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), as_level(conn, 3):
        conn.execute(statement)


@pytest.mark.parametrize("table", ["user_access", "access_log", "query_log", "index_version"])
def test_users_and_logs_are_closed_to_every_level(conn, table):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), as_level(conn, 3):
        conn.execute(f"select * from {table}")


def test_the_role_ends_with_the_transaction(conn, documents):
    owner = conn.execute("select current_user").fetchone()[0]
    with as_level(conn, 1):
        assert conn.execute("select current_user").fetchone() == ("rag_level_1",)
    assert conn.execute("select current_user").fetchone() == (owner,)
    assert conn.execute("select count(*) from documents").fetchone() == (4,)


@pytest.mark.parametrize("level", [0, 4, None, "1; reset role"])
def test_only_the_three_levels_exist(conn, level):
    with pytest.raises(ValueError), as_level(conn, level):
        pass


def test_calculations_run_as_the_level(conn, documents):
    count = Calculation("ricambi", "count_rows", None, None, None, None, ())
    assert calculate(conn, count, 2).value == 1
    with pytest.raises(Exception, match="no table named 'ricambi'"):
        calculate(conn, count, 1)


def test_settings_are_applied_with_the_role(conn):
    with as_level(conn, 2, {"rag.example": "it's set"}):
        assert conn.execute("select current_user, current_setting('rag.example')").fetchone() == (
            "rag_level_2",
            "it's set",
        )
    assert conn.execute("select current_setting('rag.example', true)").fetchone() in [
        (None,),
        ("",),
    ]

import psycopg
import pytest

from manufacturing_rag.db.connection import connect
from manufacturing_rag.db.migrate import apply_migrations, for_schema

DIMENSIONS = 1024


def unit_vector(axis: int) -> str:
    return "[" + ",".join("1" if i == axis else "0" for i in range(DIMENSIONS)) + "]"


def insert_document(conn, **overrides) -> int:
    values = {
        "source": "filesystem",
        "source_id": "manuali/pressa-3.pdf",
        "title": "Manuale pressa 3",
        "allowed_levels": [1],
        "content_hash": "hash-1",
        "doc_code": None,
        "language": "it",
    } | overrides
    columns = ", ".join(values)
    placeholders = ", ".join(f"%({k})s" for k in values)
    return conn.execute(
        f"insert into documents ({columns}) values ({placeholders}) returning id",
        values,
    ).fetchone()[0]


def insert_chunk(conn, document_id, content, index=0, embedding=None):
    conn.execute(
        "insert into chunks (document_id, chunk_index, content, embedding, embedding_model)"
        " values (%s, %s, %s, %s::vector, 'test-model')",
        (document_id, index, content, embedding or unit_vector(0)),
    )


# === Migrations ===


def test_migrations_are_applied_once(db_uri):
    assert apply_migrations(db_uri) == [
        "0001_rag_schema.sql",
        "0002_doc_code_unique_null_language.sql",
        "0003_change_tracking.sql",
        "0004_user_access.sql",
        "0005_query_log.sql",
        "0006_data_tables.sql",
        "0007_validity_periods.sql",
        "0008_level_roles.sql",
        "0009_validity_in_the_query.sql",
        "0010_erasure_log.sql",
        "0011_conversations.sql",
        "0012_api_role.sql",
    ]
    assert apply_migrations(db_uri) == []


def test_second_schema_is_a_separate_index(db_uri):
    """A benchmark corpus in its own schema never mixes with the company's."""
    first = apply_migrations(db_uri)
    assert apply_migrations(db_uri, schema="rag_bench") == first
    assert apply_migrations(db_uri, schema="rag_bench") == []

    with connect(db_uri, schema="rag_bench") as bench:
        insert_document(bench)
        assert bench.execute("select can_read('{1}'::smallint[], 1::smallint)").fetchone() == (
            True,
        )
        rls = bench.execute(
            "select relname, relrowsecurity from pg_class"
            " where relnamespace = 'rag_bench'::regnamespace"
            " and relname in ('documents', 'chunks') order by relname"
        ).fetchall()
        assert rls == [("chunks", True), ("documents", True)]
    with connect(db_uri) as company:
        assert company.execute("select count(*) from documents").fetchone() == (0,)
    with connect(db_uri, schema="rag_bench") as bench:
        assert bench.execute("select count(*) from documents").fetchone() == (1,)


def test_schema_rename_keeps_longer_words():
    migration = "-- run `manufacturing-rag-audit purge`\ncreate schema if not exists rag;\n"
    assert for_schema(migration, "rag_bench") == (
        "-- run `manufacturing-rag-audit purge`\ncreate schema if not exists rag_bench;\n"
    )
    assert for_schema(migration, "rag") == migration


@pytest.mark.parametrize("schema", ["Rag", "rag; drop table x", "1rag", ""])
def test_invalid_schema_name_is_refused(db_uri, schema):
    with pytest.raises(ValueError):
        apply_migrations(db_uri, schema=schema)


def test_rls_is_enabled_on_all_tables(conn):
    rows = conn.execute(
        "select relname, relrowsecurity from pg_class"
        " where relnamespace = 'rag'::regnamespace and relname in ('documents', 'chunks')"
        " order by relname"
    ).fetchall()
    assert rows == [("chunks", True), ("documents", True)]


# === Revisions ===


def test_only_one_active_version_per_file(conn):
    insert_document(conn, content_hash="rev-b")
    with pytest.raises(psycopg.errors.UniqueViolation):
        insert_document(conn, content_hash="rev-c")


def test_new_version_allowed_once_old_one_is_superseded(conn):
    old = insert_document(conn, content_hash="rev-b")
    conn.execute(
        "update documents set status = 'superseded', superseded_at = now() where id = %s",
        (old,),
    )
    insert_document(conn, content_hash="rev-c")


def test_same_document_code_active_once_per_language(conn):
    insert_document(conn, source_id="sop-012-it.pdf", doc_code="SOP-012", language="it")
    insert_document(conn, source_id="sop-012-en.pdf", doc_code="SOP-012", language="en")
    with pytest.raises(psycopg.errors.ExclusionViolation):
        insert_document(conn, source_id="copia/sop-012-it.pdf", doc_code="SOP-012", language="it")


def test_same_document_code_conflicts_when_language_is_unknown(conn):
    insert_document(conn, source_id="a.pdf", doc_code="SOP-012", language=None)
    with pytest.raises(psycopg.errors.ExclusionViolation):
        insert_document(conn, source_id="b.pdf", doc_code="SOP-012", language=None)


# === Validity periods (course lesson 4.1) ===


def test_same_code_in_periods_that_do_not_overlap(conn):
    """Start included, end excluded: a version ending on 1 March and one
    starting on 1 March do not overlap."""
    insert_document(
        conn,
        source_id="cgv-2024.pdf",
        doc_code="CGV",
        valid_from="2024-03-01",
        valid_to="2026-01-01",
    )
    insert_document(conn, source_id="cgv-2026.pdf", doc_code="CGV", valid_from="2026-01-01")
    with pytest.raises(psycopg.errors.ExclusionViolation):
        insert_document(conn, source_id="cgv-bozza.pdf", doc_code="CGV", valid_from="2025-12-31")


def test_open_period_overlaps_every_other(conn):
    insert_document(conn, source_id="cgv-2026.pdf", doc_code="CGV", valid_from="2026-01-01")
    with pytest.raises(psycopg.errors.ExclusionViolation):
        insert_document(conn, source_id="cgv.pdf", doc_code="CGV")


def test_period_must_end_after_it_starts(conn):
    with pytest.raises(psycopg.errors.CheckViolation):
        insert_document(conn, valid_from="2026-03-01", valid_to="2026-03-01")


def test_dates_cannot_be_changed_into_an_overlap(conn):
    insert_document(conn, source_id="old.pdf", doc_code="CGV", valid_to="2026-01-01")
    new = insert_document(conn, source_id="new.pdf", doc_code="CGV", valid_from="2026-01-01")
    with pytest.raises(psycopg.errors.ExclusionViolation):
        conn.execute("update documents set valid_from = '2025-06-01' where id = %s", (new,))


@pytest.mark.parametrize(
    "day, used",
    [
        ("2025-06-01", {"old.pdf", "senza-codice.pdf", "scaduto.pdf"}),
        ("2026-01-01", {"new.pdf", "senza-codice.pdf", "scaduto.pdf"}),
        ("2027-06-01", {"new.pdf", "senza-codice.pdf", "scaduto.pdf"}),
    ],
)
def test_search_uses_the_version_valid_that_day(conn, day, used):
    """Out of its period, a document is left out only if another version of
    its code is valid that day; otherwise it is used and labelled."""
    insert_document(conn, source_id="old.pdf", doc_code="CGV", valid_to="2026-01-01")
    insert_document(conn, source_id="new.pdf", doc_code="CGV", valid_from="2026-01-01")
    insert_document(conn, source_id="senza-codice.pdf", valid_to="2020-01-01")
    insert_document(conn, source_id="scaduto.pdf", doc_code="TRA", valid_to="2026-03-01")
    from manufacturing_rag.retrieval.search import IN_FORCE

    rows = conn.execute(
        f"select d.source_id from documents d where {IN_FORCE}", {"on": day}
    ).fetchall()
    assert {row[0] for row in rows} == used


def test_same_file_content_is_not_ingested_twice(conn):
    old = insert_document(conn, content_hash="same")
    conn.execute("update documents set status = 'superseded' where id = %s", (old,))
    with pytest.raises(psycopg.errors.UniqueViolation):
        insert_document(conn, content_hash="same")


# === Access levels ===


@pytest.mark.parametrize("levels", [[0], [3], [1, 4], [None]])
def test_allowed_levels_only_accepts_1_and_2(conn, levels):
    with pytest.raises(psycopg.errors.CheckViolation):
        insert_document(conn, allowed_levels=levels)


def test_unclassified_document_is_readable_only_by_level_3(conn):
    doc = conn.execute(
        "insert into documents (source, source_id, title, content_hash)"
        " values ('filesystem', 'x.pdf', 'x', 'h') returning allowed_levels"
    ).fetchone()
    assert doc == ([],)


@pytest.mark.parametrize(
    "allowed_levels, readable_by",
    [
        ([1], {1, 3}),
        ([2], {2, 3}),
        ([1, 2], {1, 2, 3}),
        ([], {3}),
    ],
)
def test_can_read(conn, allowed_levels, readable_by):
    for user_level in (1, 2, 3, 4, None):
        allowed = conn.execute(
            "select coalesce(can_read(%s::smallint[], %s::smallint), false)",
            (allowed_levels, user_level),
        ).fetchone()[0]
        assert allowed == (user_level in readable_by), user_level


# === Chunks ===


def test_deleting_a_document_deletes_its_chunks(conn):
    doc = insert_document(conn)
    insert_chunk(conn, doc, "Lubrificare ogni 500 ore.")
    conn.execute("delete from documents where id = %s", (doc,))
    assert conn.execute("select count(*) from chunks").fetchone() == (0,)


def test_embedding_dimension_is_enforced(conn):
    doc = insert_document(conn)
    with pytest.raises(psycopg.errors.DataException):
        insert_chunk(conn, doc, "x", embedding="[1,2,3]")


def test_vector_search_returns_nearest_chunk(conn):
    doc = insert_document(conn)
    insert_chunk(conn, doc, "cambio stampo", index=0, embedding=unit_vector(0))
    insert_chunk(conn, doc, "lubrificazione", index=1, embedding=unit_vector(1))
    row = conn.execute(
        "select content from chunks order by embedding <=> %s::vector limit 1",
        (unit_vector(1),),
    ).fetchone()
    assert row == ("lubrificazione",)


@pytest.mark.parametrize(
    "query, expected",
    [
        ("E-4521", "Allarme E-4521: pressione olio insufficiente."),
        ("4500123456", "Ricambio articolo 4500123456, guarnizione."),
        ("pressure", "Alarm E-4522: low oil pressure."),
    ],
)
def test_keyword_search_matches_codes_exactly(conn, query, expected):
    doc = insert_document(conn)
    texts = [
        "Allarme E-4521: pressione olio insufficiente.",
        "Alarm E-4522: low oil pressure.",
        "Ricambio articolo 4500123456, guarnizione.",
        "Ricambio articolo 4500123457, filtro.",
    ]
    for i, text in enumerate(texts):
        insert_chunk(conn, doc, text, index=i)
    rows = conn.execute(
        "select content from chunks where fts @@ websearch_to_tsquery('simple', %s)",
        (query,),
    ).fetchall()
    assert rows == [(expected,)]


def test_updated_at_changes_on_every_update(conn):
    doc = insert_document(conn)
    before = conn.execute("select updated_at from documents where id = %s", (doc,)).fetchone()[0]
    conn.execute("update documents set allowed_levels = '{1,2}' where id = %s", (doc,))
    after = conn.execute("select updated_at from documents where id = %s", (doc,)).fetchone()[0]
    assert after > before

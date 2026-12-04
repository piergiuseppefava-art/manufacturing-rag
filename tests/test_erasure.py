import psycopg
import pytest
from psycopg.types.json import Jsonb

from manufacturing_rag.db.connection import as_level
from manufacturing_rag.erasure import (
    FilesStillPresent,
    erase,
    find_versions,
    history,
    main,
    plan,
    similar_files,
)
from tests.test_db_schema import insert_chunk, insert_document


def add_version(conn, source_id, code, revision, status="active", language="it", chunks=2):
    doc = insert_document(
        conn,
        source_id=source_id,
        doc_code=code,
        revision=revision,
        status=status,
        language=language,
        title=f"{code} rev {revision}",
        content_hash=f"{source_id}-{revision}-{language}",
        allowed_levels=[1, 2],
    )
    for i in range(chunks):
        insert_chunk(conn, doc, f"{code} passage {i}", index=i)
    return doc


def add_audit(conn, *sources):
    conn.execute(
        "insert into query_log (reference, user_id, user_level, question, status, answer,"
        " sources) values ('r', 'u', 1, 'q', 'answered', 'a', %s)",
        (Jsonb(list(sources)),),
    )


def count(conn, table):
    return conn.execute(f"select count(*) from {table}").fetchone()[0]


@pytest.fixture
def manuals(conn):
    """MAN-400 in two revisions (Rev02 archived in another folder) and in
    English, plus an unrelated MAN-600 that must survive every erasure."""
    add_version(conn, "old/MAN-400 Rev02.pdf", "MAN-400", "02", status="superseded")
    add_version(conn, "manuali/MAN-400 Rev03.pdf", "MAN-400", "03")
    add_version(conn, "manuali/MAN-400 Rev03 EN.pdf", "MAN-400", "03", language="en")
    add_version(conn, "manuali/MAN-600 Rev01.pdf", "MAN-600", "01", chunks=3)
    return conn


def test_code_finds_every_file_revision_and_language(manuals):
    versions = find_versions(manuals, code="man-400")

    assert sorted(v.source_id for v in versions) == [
        "manuali/MAN-400 Rev03 EN.pdf",
        "manuali/MAN-400 Rev03.pdf",
        "old/MAN-400 Rev02.pdf",
    ]


def test_file_finds_only_that_file(manuals):
    versions = find_versions(manuals, file="old/MAN-400 Rev02.pdf")

    assert [(v.revision, v.status) for v in versions] == [("02", "superseded")]


def test_unknown_path_suggests_files_with_the_same_name(manuals):
    assert find_versions(manuals, file="MAN-400 Rev02.pdf") == []
    assert similar_files(manuals, "MAN-400 Rev02.pdf") == ["old/MAN-400 Rev02.pdf"]


def test_erase_deletes_versions_passages_and_embeddings(manuals):
    target = plan(manuals, find_versions(manuals, code="MAN-400"))

    assert erase(manuals, target, "admin", reason="test") == 3

    assert find_versions(manuals, code="MAN-400") == []
    assert count(manuals, "chunks") == 3  # MAN-600 only
    assert [v.doc_code for v in find_versions(manuals, code="MAN-600")] == ["MAN-600"]


def test_erased_document_is_invisible_to_every_level(manuals):
    erase(manuals, plan(manuals, find_versions(manuals, code="MAN-400")), "admin")

    for level in (1, 2, 3):
        with as_level(manuals, level) as reader:
            contents = [row[0] for row in reader.execute("select content from chunks")]
        assert contents and not any("MAN-400" in c for c in contents)


def test_erase_deletes_data_tables(conn):
    doc = add_version(conn, "erp/fatture.csv", "ERP-010", "01", chunks=1)
    table = conn.execute(
        "insert into data_tables (document_id, name, column_types, row_count)"
        " values (%s, 'fatture', '[]', 2) returning id",
        (doc,),
    ).fetchone()[0]
    conn.execute(
        "insert into data_rows (table_id, line, cells) values (%s, 2, '{}'), (%s, 3, '{}')",
        (table, table),
    )

    target = plan(conn, find_versions(conn, code="ERP-010"))
    assert target.versions[0].table_rows == 2
    erase(conn, target, "admin")

    assert count(conn, "data_tables") == 0
    assert count(conn, "data_rows") == 0


def test_erasure_is_logged_without_content(manuals):
    erase(manuals, plan(manuals, find_versions(manuals, code="MAN-400")), "admin", "req. 12")

    rows = history(manuals)
    assert len(rows) == 3
    assert {row[1] for row in rows} == {"admin"}
    assert {row[8] for row in rows} == {"req. 12"}
    log_text = str(manuals.execute("select * from erasure_log").fetchall())
    assert "passage" not in log_text


def test_erasure_log_is_not_readable_by_level_roles(manuals):
    erase(manuals, plan(manuals, find_versions(manuals, code="MAN-400")), "admin")

    with pytest.raises(psycopg.errors.InsufficientPrivilege), as_level(manuals, 3) as reader:
        reader.execute("select * from erasure_log")


def test_erasure_changes_the_index_version(manuals):
    """Cached answers built from the document are no longer served."""
    before = manuals.execute("select version from index_version").fetchone()[0]

    erase(manuals, plan(manuals, find_versions(manuals, code="MAN-600")), "admin")

    assert manuals.execute("select version from index_version").fetchone()[0] > before


def test_audit_entries_are_counted_and_kept_by_default(manuals):
    add_audit(manuals, {"file": "MAN-400 Rev03.pdf", "doc_code": "MAN-400", "revision": "03"})
    add_audit(manuals, {"file": "MAN-600 Rev01.pdf", "doc_code": "MAN-600", "revision": "01"})
    # Older entry without the file name: matched by code and revision.
    add_audit(manuals, {"doc_code": "MAN-400", "revision": "02"})

    target = plan(manuals, find_versions(manuals, code="MAN-400"))
    assert target.audit_entries == 2

    erase(manuals, target, "admin")
    assert count(manuals, "query_log") == 3


def test_audit_entries_are_deleted_on_request(manuals):
    add_audit(manuals, {"file": "MAN-400 Rev03.pdf", "doc_code": "MAN-400", "revision": "03"})
    add_audit(manuals, {"file": "MAN-600 Rev01.pdf", "doc_code": "MAN-600", "revision": "01"})

    erase(manuals, plan(manuals, find_versions(manuals, code="MAN-400")), "admin", with_audit=True)

    remaining = manuals.execute("select sources->0->>'doc_code' from query_log").fetchall()
    assert remaining == [("MAN-600",)]
    assert sum(row[7] for row in history(manuals)) == 1


def test_file_erasure_keeps_audit_of_other_revisions(manuals):
    add_audit(manuals, {"file": "MAN-400 Rev03.pdf", "doc_code": "MAN-400", "revision": "03"})

    target = plan(manuals, find_versions(manuals, file="old/MAN-400 Rev02.pdf"))

    assert target.audit_entries == 0


def test_refused_while_the_file_is_still_on_disk(conn, tmp_path):
    path = tmp_path / "SOP-012_rev C.pdf"
    path.write_bytes(b"%PDF")
    add_version(conn, str(path), "SOP-012", "C")

    target = plan(conn, find_versions(conn, file=str(path)))
    assert target.files_present == [str(path)]
    with pytest.raises(FilesStillPresent):
        erase(conn, target, "admin")
    assert count(conn, "documents") == 1

    path.unlink()
    erase(conn, plan(conn, find_versions(conn, file=str(path))), "admin")
    assert count(conn, "documents") == 0


# === Command line ===


@pytest.fixture
def cli(manuals, db_uri, monkeypatch):
    from manufacturing_rag.config import get_settings

    monkeypatch.setenv("SUPABASE_DB_URL", db_uri)
    monkeypatch.setenv("DB_SCHEMA", "rag")
    get_settings.cache_clear()
    yield manuals
    get_settings.cache_clear()


def test_cli_without_yes_changes_nothing(cli, capsys):
    main(["erase", "--code", "MAN-400"])

    out = capsys.readouterr().out
    assert "3 version(s), 6 passages" in out
    assert "Nothing erased" in out
    assert count(cli, "documents") == 4


def test_cli_with_yes_erases_and_lists_history(cli, capsys):
    main(["erase", "--code", "MAN-400", "--reason", "req. 12", "--yes"])
    main(["history"])

    out = capsys.readouterr().out
    assert "Erased 3 version(s)" in out
    assert "req. 12" in out
    assert count(cli, "documents") == 1


def test_cli_unknown_file_names_the_indexed_path(cli):
    with pytest.raises(SystemExit, match=r"old/MAN-400 Rev02\.pdf"):
        main(["erase", "--file", "MAN-400 Rev02.pdf"])

# Erasure
# Deletes a document for good: every version, its passages, embeddings and
# data tables (GDPR right to erasure, or a file indexed by mistake). Archiving
# is not enough for that: an archived version stays in the database and can
# become active again. Each erasure is recorded in rag.erasure_log, without
# the content.

import argparse
import getpass
from dataclasses import dataclass
from pathlib import Path

import psycopg

# Source of files indexed from a folder (ingestion/pipeline.py).
FILESYSTEM = "filesystem"


@dataclass(frozen=True)
class Version:
    id: int
    source: str
    source_id: str
    doc_code: str | None
    title: str
    revision: str | None
    language: str | None
    status: str
    chunks: int
    table_rows: int

    @property
    def file(self) -> str:
        return Path(self.source_id).name


@dataclass(frozen=True)
class Plan:
    """What an erasure would delete, before anything is deleted."""

    versions: list[Version]
    audit_entries: int  # audit log entries whose sources cite these versions
    files_present: list[str]  # source files still on disk: would be indexed again

    @property
    def chunks(self) -> int:
        return sum(v.chunks for v in self.versions)


def find_versions(
    conn: psycopg.Connection, *, code: str | None = None, file: str | None = None
) -> list[Version]:
    """Every stored version, in any status, of a document code (all files and
    languages) or of one file (the path as it was indexed, or its absolute path)."""
    if (code is None) == (file is None):
        raise ValueError("give exactly one of code and file")
    if code is not None:
        condition, params = "lower(d.doc_code) = lower(%s)", [code]
    else:
        condition = "d.source_id = any(%s)"
        params = [[file, str(Path(file).resolve())]]
    rows = conn.execute(
        f"""
        select d.id, d.source, d.source_id, d.doc_code, d.title, d.revision, d.language,
               d.status,
               (select count(*) from chunks c where c.document_id = d.id),
               coalesce((select t.row_count from data_tables t where t.document_id = d.id), 0)
        from documents d
        where {condition}
        order by d.source_id, d.ingested_at
        """,
        params,
    ).fetchall()
    return [Version(*row) for row in rows]


def similar_files(conn: psycopg.Connection, file: str) -> list[str]:
    """Indexed paths ending with the same file name: a hint when a path matches nothing."""
    rows = conn.execute(
        "select distinct source_id from documents where source_id like %s order by 1",
        ("%" + Path(file).name,),
    ).fetchall()
    return [row[0] for row in rows if Path(row[0]).name == Path(file).name]


def _audit_condition(versions: list[Version]) -> tuple[str, list]:
    """Audit entries citing one of the versions: by file name, or by code and
    revision for entries written before sources carried the file name."""
    files = sorted({v.file for v in versions})
    pairs = sorted({(v.doc_code, v.revision) for v in versions if v.doc_code and v.revision})
    condition = (
        "exists (select from jsonb_array_elements(q.sources) s"
        " where s->>'file' = any(%s)"
        " or (s->>'file' is null and (s->>'doc_code', s->>'revision') in"
        " (select * from unnest(%s::text[], %s::text[]))))"
    )
    return condition, [files, [p[0] for p in pairs], [p[1] for p in pairs]]


def plan(conn: psycopg.Connection, versions: list[Version]) -> Plan:
    audit_entries = 0
    if versions:
        condition, params = _audit_condition(versions)
        audit_entries = conn.execute(
            f"select count(*) from query_log q where {condition}", params
        ).fetchone()[0]
    present = sorted(
        {v.source_id for v in versions if v.source == FILESYSTEM and Path(v.source_id).exists()}
    )
    return Plan(versions, audit_entries, present)


class FilesStillPresent(Exception):
    pass


def erase(
    conn: psycopg.Connection,
    target: Plan,
    erased_by: str,
    reason: str | None = None,
    with_audit: bool = False,
) -> int:
    """Deletes the planned versions (passages, embeddings and data tables go
    with them) and, with `with_audit`, the audit entries citing them; records
    the erasure. One transaction: all or nothing. Returns versions erased.

    Refused while a source file is still on disk, since the next ingest would
    index it again."""
    if target.files_present:
        raise FilesStillPresent(
            "remove these files from the document folder first, otherwise the next"
            " ingest indexes them again: " + ", ".join(target.files_present)
        )
    if not target.versions:
        return 0
    ids = [v.id for v in target.versions]
    with conn.transaction():
        audit_deleted = 0
        if with_audit:
            condition, params = _audit_condition(target.versions)
            audit_deleted = conn.execute(
                f"delete from query_log q where {condition}", params
            ).rowcount
        # Passages, embeddings and data tables are deleted by cascade.
        deleted = conn.execute("delete from documents where id = any(%s)", (ids,)).rowcount
        if deleted != len(ids):
            raise RuntimeError("the documents changed during the erasure: nothing erased")
        for i, v in enumerate(target.versions):
            conn.execute(
                """
                insert into erasure_log (erased_by, reason, source, source_id, doc_code, title,
                                         revision, language, status, chunks, audit_entries)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    erased_by,
                    reason,
                    v.source,
                    v.source_id,
                    v.doc_code,
                    v.title,
                    v.revision,
                    v.language,
                    v.status,
                    v.chunks,
                    # Counted once, on the first version of the erasure.
                    audit_deleted if i == 0 else 0,
                ),
            )
    return deleted


def history(conn: psycopg.Connection) -> list[tuple]:
    return conn.execute(
        """
        select erased_at, erased_by, coalesce(doc_code, '-'), coalesce(revision, '-'),
               source_id, status, chunks, audit_entries, coalesce(reason, '')
        from erasure_log order by erased_at, id
        """
    ).fetchall()


def _describe(v: Version) -> str:
    parts = [v.doc_code or "(no code)", f"rev {v.revision}" if v.revision else None, v.language]
    head = " ".join(p for p in parts if p)
    rows = f", {v.table_rows} table rows" if v.table_rows else ""
    return f"  {v.status:<10} {head:<24} {v.chunks} passages{rows}  {v.source_id}"


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `manufacturing-rag-forget` script."""
    from manufacturing_rag.config import get_settings
    from manufacturing_rag.db.connection import connect

    parser = argparse.ArgumentParser(
        prog="manufacturing-rag-forget",
        description="Erase a document for good: every version, passage and embedding.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    erase_cmd = commands.add_parser("erase", help="show what would be erased; erase it with --yes")
    which = erase_cmd.add_mutually_exclusive_group(required=True)
    which.add_argument("--code", help="document code: every file, revision and language")
    which.add_argument("--file", help="one file, with the path used when it was indexed")
    erase_cmd.add_argument("--reason", help="why, kept in the erasure log (e.g. request number)")
    erase_cmd.add_argument(
        "--audit",
        action="store_true",
        help="also delete the audit log entries whose answers cite the document",
    )
    erase_cmd.add_argument("--yes", action="store_true", help="erase; without it nothing changes")
    commands.add_parser("history", help="list past erasures")
    args = parser.parse_args(argv)

    settings = get_settings()
    if settings.supabase_db_url is None:
        raise SystemExit("SUPABASE_DB_URL is not set")

    with connect(settings.supabase_db_url.get_secret_value(), settings.db_schema) as conn:
        if args.command == "history":
            for row in history(conn):
                erased_at, by, code, revision, source_id, status, chunks, audit, reason = row
                print(
                    f"{erased_at:%Y-%m-%d %H:%M}  {by:<12} {code} rev {revision} ({status},"
                    f" {chunks} passages, {audit} audit entries)  {source_id}  {reason}".rstrip()
                )
            return

        versions = find_versions(conn, code=args.code, file=args.file)
        if not versions:
            hint = ""
            if args.file:
                similar = similar_files(conn, args.file)
                if similar:
                    hint = "; indexed with that name: " + ", ".join(similar)
            raise SystemExit(f"nothing indexed for {args.code or args.file}{hint}")

        target = plan(conn, versions)
        print(f"Schema {settings.db_schema}: {len(versions)} version(s), {target.chunks} passages")
        for v in versions:
            print(_describe(v))
        audit_note = "deleted" if args.audit else "kept (add --audit to delete them)"
        print(f"Audit log entries citing it: {target.audit_entries}, {audit_note}")

        if target.files_present:
            raise SystemExit(
                "Nothing erased: remove these files from the document folder first,"
                " otherwise the next ingest indexes them again:\n  "
                + "\n  ".join(target.files_present)
            )
        if not args.yes:
            print("Nothing erased: run again with --yes to erase.")
            return
        erased = erase(conn, target, getpass.getuser(), args.reason, args.audit)
        print(
            f"Erased {erased} version(s). Backups made before now still contain them:"
            " see docs/operations.md, Erasing a document."
        )

# Document Store
# Writes to rag.documents / rag.chunks. A new version and its chunks are
# written in one transaction: a failure leaves the previous version active.

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date
from enum import Enum

import psycopg
from psycopg.types.json import Jsonb

from manufacturing_rag.ingestion.parsing import Chunk
from manufacturing_rag.ingestion.tabular import Table


@dataclass(frozen=True)
class DocumentVersion:
    source: str
    source_id: str
    title: str
    content_hash: str
    allowed_levels: list[int]
    doc_code: str | None = None
    revision: str | None = None
    language: str | None = None
    mime_type: str | None = None
    source_url: str | None = None
    valid_from: date | None = None
    valid_to: date | None = None  # excluded


# A document code active in an overlapping period (0007_validity_periods.sql),
# or, on an older schema, already active.
CODE_CONFLICT = (psycopg.errors.ExclusionViolation, psycopg.errors.UniqueViolation)


class StoredState(Enum):
    NEW = "new"  # no active version of this file
    CHANGED = "changed"  # different content, or embedded with another model
    UNCHANGED = "unchanged"


def stored_state(
    conn: psycopg.Connection,
    source: str,
    source_id: str,
    content_hash: str,
    embedding_model: str,
) -> StoredState:
    row = conn.execute(
        """
        select d.content_hash = %s
               and not exists (select from chunks c
                               where c.document_id = d.id and c.embedding_model <> %s)
        from documents d
        where d.source = %s and d.source_id = %s and d.status = 'active'
        """,
        (content_hash, embedding_model, source, source_id),
    ).fetchone()
    if row is None:
        return StoredState.NEW
    return StoredState.UNCHANGED if row[0] else StoredState.CHANGED


def update_metadata(
    conn: psycopg.Connection,
    source: str,
    source_id: str,
    allowed_levels: list[int],
    valid_from: date | None,
    valid_to: date | None,
) -> list[str]:
    """Reclassify the active version and set its validity period; returns
    what changed ("levels", "validity"). Raises one of CODE_CONFLICT if the
    new period overlaps another active version of the same code."""
    row = conn.execute(
        """
        select allowed_levels, valid_from, valid_to from documents
        where source = %s and source_id = %s and status = 'active'
        """,
        (source, source_id),
    ).fetchone()
    if row is None:
        return []
    changed = []
    if sorted(row[0]) != sorted(allowed_levels):
        changed.append("levels")
    if (row[1], row[2]) != (valid_from, valid_to):
        changed.append("validity")
    if changed:
        conn.execute(
            """
            update documents set allowed_levels = %s, valid_from = %s, valid_to = %s
            where source = %s and source_id = %s and status = 'active'
            """,
            (allowed_levels, valid_from, valid_to, source, source_id),
        )
    return changed


def save_version(
    conn: psycopg.Connection,
    version: DocumentVersion,
    chunks: Sequence[Chunk],
    embeddings: Sequence[Sequence[float]],
    embedding_model: str,
    table: Table | None = None,
) -> int:
    """Store a new active version with its chunks (and its data rows, for a
    table); supersede the previous one.

    Raises one of CODE_CONFLICT if another file holds the same document code
    and language as an active version valid in an overlapping period.
    """
    if len(chunks) != len(embeddings):
        raise ValueError(f"{len(chunks)} chunks but {len(embeddings)} embeddings")
    with conn.transaction():
        # The same content stored before (an older version read again with
        # --force, or the active one embedded with another model) is replaced
        # rather than reactivated; see reactivate() for the cheap path.
        conn.execute(
            "delete from documents where source = %s and source_id = %s and content_hash = %s",
            (version.source, version.source_id, version.content_hash),
        )
        conn.execute(
            """
            update documents set status = 'superseded', superseded_at = now()
            where source = %s and source_id = %s and status = 'active'
            """,
            (version.source, version.source_id),
        )
        document_id = conn.execute(
            """
            insert into documents (source, source_id, doc_code, title, revision,
                                   allowed_levels, language, mime_type, source_url,
                                   content_hash, valid_from, valid_to)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            returning id
            """,
            (
                version.source,
                version.source_id,
                version.doc_code,
                version.title,
                version.revision,
                version.allowed_levels,
                version.language,
                version.mime_type,
                version.source_url,
                version.content_hash,
                version.valid_from,
                version.valid_to,
            ),
        ).fetchone()[0]
        with conn.cursor() as cursor:
            cursor.executemany(
                """
                insert into chunks (document_id, chunk_index, content, section,
                                    page_start, page_end, token_count, embedding,
                                    embedding_model)
                values (%s, %s, %s, %s, %s, %s, %s, %s::vector, %s)
                """,
                [
                    (
                        document_id,
                        index,
                        chunk.content,
                        chunk.section,
                        chunk.page_start,
                        chunk.page_end,
                        chunk.token_count,
                        vector_literal(embedding),
                        embedding_model,
                    )
                    for index, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True))
                ],
            )
        if table is not None:
            _save_table(conn, document_id, table)
    return document_id


def _save_table(conn: psycopg.Connection, document_id: int, table: Table) -> None:
    columns = [
        {k: v for k, v in asdict(column).items() if v is not None} for column in table.columns
    ]
    table_id = conn.execute(
        "insert into data_tables (document_id, name, column_types, row_count)"
        " values (%s, %s, %s, %s) returning id",
        (document_id, table.name, Jsonb(columns), len(table.rows)),
    ).fetchone()[0]
    with conn.cursor() as cursor:
        cursor.executemany(
            "insert into data_rows (table_id, line, cells) values (%s, %s, %s)",
            [(table_id, line, Jsonb(cells)) for line, cells in table.rows],
        )


def active_holder_of_code(
    conn: psycopg.Connection,
    doc_code: str,
    language: str | None,
    valid_from: date | None = None,
    valid_to: date | None = None,
    other_than: str | None = None,
) -> str | None:
    """source_id of an active file using this document code in a period that
    overlaps the given one (open by default)."""
    row = conn.execute(
        """
        select source_id from documents
        where doc_code = %s and language is not distinct from %s and status = 'active'
          and daterange(valid_from, valid_to, '[)') && daterange(%s, %s, '[)')
          and source_id is distinct from %s
        order by id limit 1
        """,
        (doc_code, language, valid_from, valid_to, other_than),
    ).fetchone()
    return row[0] if row else None


def has_active(conn: psycopg.Connection, source: str, source_id: str) -> bool:
    row = conn.execute(
        "select exists (select from documents"
        " where source = %s and source_id = %s and status = 'active')",
        (source, source_id),
    ).fetchone()
    return row[0]


@dataclass(frozen=True)
class MissingDocument:
    id: int
    source_id: str
    content_hash: str
    title: str


def missing_active(
    conn: psycopg.Connection, source: str, prefix: str, seen: Sequence[str], embedding_model: str
) -> list[MissingDocument]:
    """Active documents under `prefix` whose file was not seen in this run and
    whose chunks were all embedded with `embedding_model`: candidates for a
    rename, which keeps their chunks."""
    rows = conn.execute(
        """
        select d.id, d.source_id, d.content_hash, d.title from documents d
        where d.source = %s and d.status = 'active'
          and starts_with(d.source_id, %s) and not (d.source_id = any(%s))
          and not exists (select from chunks c
                          where c.document_id = d.id and c.embedding_model <> %s)
        order by d.id
        """,
        (source, prefix, list(seen), embedding_model),
    ).fetchall()
    return [MissingDocument(*row) for row in rows]


def load_chunks(conn: psycopg.Connection, document_id: int) -> list[tuple[int, Chunk]]:
    """(chunk id, chunk) of a document, in order."""
    rows = conn.execute(
        "select id, content, section, page_start, page_end, token_count from chunks"
        " where document_id = %s order by chunk_index",
        (document_id,),
    ).fetchall()
    return [(row[0], Chunk(*row[1:])) for row in rows]


@dataclass(frozen=True)
class ChunkUpdate:
    id: int
    content: str
    token_count: int
    embedding: Sequence[float]


def rename(
    conn: psycopg.Connection,
    document_id: int,
    version: DocumentVersion,
    chunks: Sequence[ChunkUpdate],
    table_name: str | None,
) -> None:
    """Move a document to a new file name, keeping its id and its chunks.

    Only what depends on the name changes: source_id, title, code, revision,
    levels, the first line of each chunk (which names the file) with its
    embedding, and the data table name. Raises
    one of CODE_CONFLICT if the new name carries a document code another
    active file holds in an overlapping period. Earlier versions of the file move with
    it, so its history stays in one place.
    """
    with conn.transaction():
        old_source_id = conn.execute(
            "select source_id from documents where id = %s", (document_id,)
        ).fetchone()[0]
        # A stored copy at the new name with the same content as a version
        # being moved would break unique (source, source_id, content_hash).
        conn.execute(
            """
            delete from documents
            where source = %s and source_id = %s and status <> 'active'
              and content_hash in (select content_hash from documents
                                   where source = %s and source_id = %s)
            """,
            (version.source, version.source_id, version.source, old_source_id),
        )
        conn.execute(
            "update documents set source_id = %s"
            " where source = %s and source_id = %s and status <> 'active'",
            (version.source_id, version.source, old_source_id),
        )
        conn.execute(
            """
            update documents set source_id = %s, title = %s, doc_code = %s, revision = %s,
                                 allowed_levels = %s, source_url = %s,
                                 valid_from = %s, valid_to = %s
            where id = %s
            """,
            (
                version.source_id,
                version.title,
                version.doc_code,
                version.revision,
                version.allowed_levels,
                version.source_url,
                version.valid_from,
                version.valid_to,
                document_id,
            ),
        )
        with conn.cursor() as cursor:
            cursor.executemany(
                "update chunks set content = %s, token_count = %s, embedding = %s::vector"
                " where id = %s",
                [(c.content, c.token_count, vector_literal(c.embedding), c.id) for c in chunks],
            )
        if table_name is not None:
            conn.execute(
                "update data_tables set name = %s where document_id = %s",
                (table_name, document_id),
            )


def reactivate(
    conn: psycopg.Connection,
    source: str,
    source_id: str,
    content_hash: str,
    embedding_model: str,
    allowed_levels: list[int],
    file_stem: str,
    valid_from: date | None = None,
    valid_to: date | None = None,
) -> int | None:
    """Make an archived or superseded version with this exact content active
    again, without reading the file: a restored file, or one reverted to an
    earlier content. Returns its id, or None if there is no such version, or
    it was embedded with another model, or its chunks name the file
    differently (a version stored before a rename).

    Raises one of CODE_CONFLICT if its document code is held by another
    active file in an overlapping period.
    """
    with conn.transaction():
        row = conn.execute(
            """
            select d.id from documents d
            where d.source = %s and d.source_id = %s and d.content_hash = %s
              and d.status <> 'active'
              and not exists (select from chunks c
                              where c.document_id = d.id
                                and (c.embedding_model <> %s
                                     or not (starts_with(c.content, %s || E'\n')
                                             or starts_with(c.content, %s || ' – '))))
            """,
            (source, source_id, content_hash, embedding_model, file_stem, file_stem),
        ).fetchone()
        if row is None:
            return None
        conn.execute(
            """
            update documents set status = 'superseded', superseded_at = now()
            where source = %s and source_id = %s and status = 'active'
            """,
            (source, source_id),
        )
        conn.execute(
            """
            update documents set status = 'active', superseded_at = null, allowed_levels = %s,
                                 valid_from = %s, valid_to = %s
            where id = %s
            """,
            (allowed_levels, valid_from, valid_to, row[0]),
        )
    return row[0]


def archive_missing(
    conn: psycopg.Connection, source: str, prefix: str, seen: Sequence[str]
) -> list[str]:
    """Archive active files under `prefix` that were not seen in this run."""
    rows = conn.execute(
        """
        update documents set status = 'archived', superseded_at = now()
        where source = %s and status = 'active'
          and starts_with(source_id, %s) and not (source_id = any(%s))
        returning source_id
        """,
        (source, prefix, list(seen)),
    ).fetchall()
    return sorted(row[0] for row in rows)


def vector_literal(values: Sequence[float]) -> str:
    return "[" + ",".join(repr(float(v)) for v in values) + "]"

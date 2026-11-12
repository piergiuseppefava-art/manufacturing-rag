# Document Store
# Writes to rag.documents / rag.chunks. A new version and its chunks are
# written in one transaction: a failure leaves the previous version active.

from collections.abc import Sequence
from dataclasses import asdict, dataclass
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


def update_levels(
    conn: psycopg.Connection, source: str, source_id: str, allowed_levels: list[int]
) -> bool:
    """Reclassify the active version; True if its levels changed."""
    cursor = conn.execute(
        """
        update documents set allowed_levels = %s
        where source = %s and source_id = %s and status = 'active'
          and allowed_levels <> %s::smallint[]
        """,
        (allowed_levels, source, source_id, allowed_levels),
    )
    return cursor.rowcount > 0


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

    Raises psycopg.errors.UniqueViolation if another file already holds the
    same document code and language as an active version.
    """
    if len(chunks) != len(embeddings):
        raise ValueError(f"{len(chunks)} chunks but {len(embeddings)} embeddings")
    with conn.transaction():
        # The same content stored before (an older version, or the active one
        # embedded with another model) is replaced rather than reactivated.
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
                                   content_hash)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
    conn: psycopg.Connection, doc_code: str, language: str | None
) -> str | None:
    """source_id of the active file already using this document code."""
    row = conn.execute(
        """
        select source_id from documents
        where doc_code = %s and language is not distinct from %s and status = 'active'
        """,
        (doc_code, language),
    ).fetchone()
    return row[0] if row else None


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

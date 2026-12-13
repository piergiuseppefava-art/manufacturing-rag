# Safety Passages
# Search ranks passages by how much they look like the question, and safety
# notes rarely do: in the final test (eval/finale, f28) a question about
# opening the electrical cabinet got the procedure's steps but neither its
# "Attenzione / sicurezza" section nor the manual's lockout rule, and the
# answer left both out. Safety notes are therefore attached to what search
# found, like the instructions that come with a spare part:
#   1. the safety section of every document a passage comes from (manuals
#      excepted: their safety chapter is general, and a question about a
#      technical value would otherwise always carry it);
#   2. when 1 attaches anything (the work concerns the machine), the general
#      safety chapter of the manuals that best matches the question.
# Always within the reader's access level and the documents in force.

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import psycopg

from manufacturing_rag.db.connection import LEVELS, as_level
from manufacturing_rag.ingestion.embeddings import Embedder
from manufacturing_rag.ingestion.store import vector_literal
from manufacturing_rag.retrieval.search import IN_FORCE, Passage

_COLUMNS = """c.id, d.id, d.title, d.doc_code, d.revision, d.source_id, d.source_url,
       c.section, c.page_start, c.page_end, c.content, 0.0::float, d.valid_from, d.valid_to"""


@dataclass(frozen=True)
class SafetyRules:
    # PostgreSQL regular expressions, case-insensitive.
    section_pattern: str = "(sicurezza|safety)"  # section titles holding safety notes
    manual_pattern: str = "^MAN-"  # document codes of the manuals with general rules
    max_passages: int = 3  # 0 turns the safety passages off

    def attach(
        self,
        conn: psycopg.Connection,
        embedder: Embedder,
        question: str,
        passages: list[Passage],
        user_level: int | None,
        on: date | None = None,
        vector: Sequence[float] | None = None,
    ) -> list[Passage]:
        """The passages followed by the safety passages they call for.

        `vector`: the question's embedding, as the search computed it. Pass
        it: `conn` is held while this runs, and embedding the question again
        here would keep the connection busy for nothing.
        """
        if self.max_passages <= 0 or user_level not in LEVELS or not passages:
            return passages
        on = on or date.today()
        present = {p.chunk_id for p in passages}
        documents = list(dict.fromkeys(p.document_id for p in passages if p.chunk_id))
        with as_level(conn, user_level):
            own = conn.execute(
                f"""
                select {_COLUMNS}
                from chunks c join documents d on d.id = c.document_id
                where d.id = any(%(documents)s) and d.status = 'active'
                  and can_read(d.allowed_levels, %(level)s::smallint)
                  and c.section ~* %(pattern)s
                  and (d.doc_code is null or d.doc_code !~* %(manual)s)
                order by array_position(%(documents)s, d.id), c.chunk_index
                """,
                {
                    "documents": documents,
                    "level": user_level,
                    "pattern": self.section_pattern,
                    "manual": self.manual_pattern,
                },
            ).fetchall()
        extra = [Passage(*row) for row in own if row[0] not in present]
        already_safety = any(p.chunk_id in {row[0] for row in own} for p in passages)
        if extra or already_safety:
            with as_level(conn, user_level):
                general = conn.execute(
                    f"""
                    select {_COLUMNS}
                    from chunks c join documents d on d.id = c.document_id
                    where d.status = 'active'
                      and can_read(d.allowed_levels, %(user_level)s::smallint)
                      and {IN_FORCE}
                      and d.doc_code ~* %(manual)s
                      and c.section ~* %(pattern)s
                      and c.embedding_model = %(model)s
                    order by c.embedding <=> %(vector)s::vector
                    limit 1
                    """,
                    {
                        "user_level": user_level,
                        "on": on,
                        "manual": self.manual_pattern,
                        "pattern": self.section_pattern,
                        "model": embedder.model_name,
                        "vector": vector_literal(
                            vector if vector is not None else embedder.embed_query(question)
                        ),
                    },
                ).fetchall()
            general_passages = [
                Passage(*row)
                for row in general
                if row[0] not in present | {p.chunk_id for p in extra}
            ]
            # The general rule first: it is what a document-specific note assumes.
            extra = general_passages + extra
        return passages + extra[: self.max_passages]

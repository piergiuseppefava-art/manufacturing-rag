# Search
# One SQL query finds the candidate passages; the reranker, when on, puts
# them in their final order. Three methods (METHODS):
# - vector: meaning, across languages. The default (RETRIEVAL_METHOD): with
#   the reranker it found every required passage in 59 of 66 development
#   questions, against 58 for hybrid.
# - keyword: Postgres full-text, for exact codes such as E-4521.
# - hybrid: both lists merged with Reciprocal Rank Fusion.
# Access level, document status, validity on the day of the question and
# embedding model are filtered inside each search, never after.

from collections.abc import Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, replace
from datetime import date

import psycopg
from psycopg_pool import ConnectionPool

from manufacturing_rag.db.connection import LEVELS, as_level
from manufacturing_rag.ingestion.embeddings import Embedder
from manufacturing_rag.ingestion.store import vector_literal
from manufacturing_rag.retrieval.reranker import Reranker

# Standard RRF constant: dampens the advantage of the very first ranks.
RRF_K = 60

# Words too common to help keyword search; vector search still sees them.
STOPWORDS = sorted(
    set(
        "il lo la i gli le un una uno di da del della dei delle degli al alla ai "
        "alle dal dalla nel nella nei sul sulla per con su tra fra che chi cosa "
        "come dove quando quale quali qual quanto quanti è e o non si ci mi ti "
        "devo deve posso può sono ho ha questo questa quello quella "
        "the a an of to in on at by for with from and or not is are be do does "
        "what which who how where when should can could i my it this that".split()
    )
)

# Whether search uses document d on day %(on)s (course lesson 4.1). Documents
# without a code, and documents valid that day, are used. A document outside
# its period is left out only when another active version of the same code is
# valid that day; otherwise it is used and the answer says it has expired or
# is not yet in force. Written into the query, not as a database function: the
# planner cannot expand a function with a subquery, and then gives up the HNSW
# index for an exact scan of every chunk (eval/rapporti/inventario-scala-*).
IN_FORCE = """(
    d.doc_code is null
    or daterange(d.valid_from, d.valid_to, '[)') @> %(on)s::date
    or not exists (
        select from documents o
        where o.status = 'active'
          and o.doc_code = d.doc_code
          and o.language is not distinct from d.language
          and o.id <> d.id
          and daterange(o.valid_from, o.valid_to, '[)') @> %(on)s::date
    )
)"""

_SEARCH_SQL = """
with
query_terms as (
    select string_agg(quote_literal(lexeme), ' | ')::tsquery as q
    from unnest(to_tsvector('simple', %(query)s))
    where not (lexeme = any(%(stopwords)s))
),
vector_hits as (
    select id, row_number() over (order by distance) as rank
    from (
        select c.id, c.embedding <=> %(vector)s::vector as distance
        from chunks c
        join documents d on d.id = c.document_id
        where d.status = 'active'
          and can_read(d.allowed_levels, %(user_level)s::smallint)
          and {in_force}
          and c.embedding_model = %(model)s
        order by distance
        limit %(candidates)s
    ) nearest
),
keyword_hits as (
    select c.id, row_number() over (order by ts_rank_cd(c.fts, t.q) desc, c.id) as rank
    from chunks c
    join documents d on d.id = c.document_id
    cross join query_terms t
    where c.fts @@ t.q
      and d.status = 'active'
      and can_read(d.allowed_levels, %(user_level)s::smallint)
      and {in_force}
      and c.embedding_model = %(model)s
    order by ts_rank_cd(c.fts, t.q) desc, c.id
    limit %(candidates)s
),
fused as (
    select id,
           sum(1.0 / (%(rrf_k)s + rank)) as score,
           min(rank) filter (where method = 'keyword') as keyword_rank
    from (select id, rank, 'vector' as method from vector_hits where %(use_vector)s
          union all
          select id, rank, 'keyword' from keyword_hits where %(use_keyword)s) hits
    group by id
)
select c.id, d.id, d.title, d.doc_code, d.revision, d.source_id, d.source_url,
       c.section, c.page_start, c.page_end, c.content, f.score::float,
       d.valid_from, d.valid_to
from fused f
join chunks c on c.id = f.id
join documents d on d.id = c.document_id
-- On equal scores, the exact word/code match wins (e.g. alarm E-4621 over E-4521).
order by f.score desc, f.keyword_rank nulls last, c.id
limit %(candidates)s
""".replace("{in_force}", IN_FORCE)


@dataclass(frozen=True)
class Passage:
    chunk_id: int
    document_id: int
    title: str
    doc_code: str | None
    revision: str | None
    source_id: str
    source_url: str | None
    section: str | None
    page_start: int | None
    page_end: int | None
    content: str
    score: float  # fusion score, or reranker score when a reranker ran
    valid_from: date | None = None
    valid_to: date | None = None  # excluded


def supports_iterative_scan(conn: psycopg.Connection) -> bool:
    """pgvector 0.8+ keeps scanning the index until enough rows pass the
    access filters; older versions may return fewer than `candidates`."""
    version = conn.execute(
        "select extversion from pg_extension where extname = 'vector'"
    ).fetchone()[0]
    return tuple(int(part) for part in version.split(".")[:2]) >= (0, 8)


# vector / keyword: one list only; hybrid: both, fused. The default is the
# service's (Settings.retrieval_method); the others stay available to
# measure what each method contributes (course lesson 2.7).
METHODS = ("hybrid", "vector", "keyword")
DEFAULT_METHOD = "vector"


class Retriever:
    """Search within one access level.

    `conn` is a connection, or a pool: with a pool, a connection is taken
    only for the query and returned before the reranker runs, which takes
    seconds on CPU and needs no database.
    """

    def __init__(
        self,
        conn: psycopg.Connection | ConnectionPool,
        embedder: Embedder,
        reranker: Reranker | None = None,
        candidates: int = 30,
        top_k: int = 5,
        iterative_scan: bool | None = None,
        method: str = DEFAULT_METHOD,
        ef_search: int = 100,
    ):
        if method not in METHODS:
            raise ValueError(f"method must be one of {', '.join(METHODS)}")
        self.conn = conn
        self.embedder = embedder
        self.reranker = reranker
        self.candidates = candidates
        self.top_k = top_k
        self.method = method
        self.ef_search = ef_search
        # None: detect now. Pass it when creating many retrievers.
        if iterative_scan is None:
            with self._connection() as c:
                iterative_scan = supports_iterative_scan(c)
        self._iterative_scan = iterative_scan

    def _connection(self) -> AbstractContextManager[psycopg.Connection]:
        if isinstance(self.conn, ConnectionPool):
            return self.conn.connection()
        return nullcontext(self.conn)

    def search(
        self,
        query: str,
        user_level: int | None,
        on: date | None = None,
        top_k: int | None = None,
        vector: Sequence[float] | None = None,
    ) -> list[Passage]:
        """Best `top_k` (default: the retriever's) passages for `query` that a
        user of `user_level` may read, from the documents used on day `on`
        (default: today). `vector`: the query's embedding, if already computed."""
        if user_level not in LEVELS:  # None or unknown: reads nothing
            return []
        if vector is None:
            vector = self.embedder.embed_query(query)
        params = {
            "on": on or date.today(),
            "query": query,
            "stopwords": STOPWORDS,
            "vector": vector_literal(vector),
            "user_level": user_level,
            "model": self.embedder.model_name,
            "candidates": self.candidates,
            "rrf_k": RRF_K,
            "use_vector": self.method in ("hybrid", "vector"),
            "use_keyword": self.method in ("hybrid", "keyword"),
        }
        settings = {"hnsw.ef_search": str(self.ef_search)}
        if self._iterative_scan:
            settings["hnsw.iterative_scan"] = "relaxed_order"
        with self._connection() as conn, as_level(conn, user_level, settings):
            rows = conn.execute(_SEARCH_SQL, params).fetchall()
        passages = [Passage(*row) for row in rows]

        if self.reranker is not None and passages:
            scores = self.reranker.score(query, [p.content for p in passages])
            passages = [
                replace(p, score=s)
                for p, s in sorted(zip(passages, scores, strict=True), key=lambda ps: -ps[1])
            ]
        return passages[: top_k or self.top_k]

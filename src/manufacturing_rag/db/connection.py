import psycopg
from psycopg import sql
from psycopg_pool import ConnectionPool

DEFAULT_SCHEMA = "rag"


def _search_path(schema: str) -> sql.Composed:
    return sql.SQL("set search_path = {}, extensions, public").format(sql.Identifier(schema))


def connect(conninfo: str, schema: str = DEFAULT_SCHEMA) -> psycopg.Connection:
    """Autocommit connection with the RAG schema and pgvector on the search path.

    `schema` selects one index: the company documents live in "rag"; a
    benchmark corpus or an experiment uses its own schema, so its documents
    never mix with the others. Use `with conn.transaction():` for anything
    that must be atomic.
    """
    conn = psycopg.connect(conninfo, autocommit=True)
    conn.execute(_search_path(schema))
    return conn


def create_pool(conninfo: str, max_size: int = 5, schema: str = DEFAULT_SCHEMA) -> ConnectionPool:
    """Pool of connections configured like `connect()`, for the API."""
    return ConnectionPool(
        conninfo,
        min_size=1,
        max_size=max_size,
        kwargs={"autocommit": True},
        configure=lambda conn: conn.execute(_search_path(schema)),
        open=True,
    )

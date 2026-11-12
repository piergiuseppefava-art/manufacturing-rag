import psycopg
from psycopg import sql
from psycopg_pool import ConnectionPool

DEFAULT_SCHEMA = "rag"

# TCP keepalives: a connection the server or the network dropped silently
# fails within about a minute instead of leaving a query waiting forever.
KEEPALIVES = {
    "keepalives": 1,
    "keepalives_idle": 30,
    "keepalives_interval": 10,
    "keepalives_count": 3,
}


def _search_path(schema: str) -> sql.Composed:
    return sql.SQL("set search_path = {}, extensions, public").format(sql.Identifier(schema))


def connect(conninfo: str, schema: str = DEFAULT_SCHEMA) -> psycopg.Connection:
    """Autocommit connection with the RAG schema and pgvector on the search path.

    `schema` selects one index: the company documents live in "rag"; a
    benchmark corpus or an experiment uses its own schema, so its documents
    never mix with the others. Use `with conn.transaction():` for anything
    that must be atomic.
    """
    conn = psycopg.connect(conninfo, autocommit=True, **KEEPALIVES)
    conn.execute(_search_path(schema))
    return conn


def create_pool(conninfo: str, max_size: int = 5, schema: str = DEFAULT_SCHEMA) -> ConnectionPool:
    """Pool of connections configured like `connect()`, for the API."""
    return ConnectionPool(
        conninfo,
        min_size=1,
        max_size=max_size,
        kwargs={"autocommit": True, **KEEPALIVES},
        configure=lambda conn: conn.execute(_search_path(schema)),
        open=True,
    )

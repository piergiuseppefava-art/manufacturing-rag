import psycopg
from psycopg_pool import ConnectionPool

_SEARCH_PATH = "set search_path = rag, extensions, public"


def connect(conninfo: str) -> psycopg.Connection:
    """Autocommit connection with the rag schema and pgvector on the search path.

    Use `with conn.transaction():` for anything that must be atomic.
    """
    conn = psycopg.connect(conninfo, autocommit=True)
    conn.execute(_SEARCH_PATH)
    return conn


def create_pool(conninfo: str, max_size: int = 5) -> ConnectionPool:
    """Pool of connections configured like `connect()`, for the API."""
    return ConnectionPool(
        conninfo,
        min_size=1,
        max_size=max_size,
        kwargs={"autocommit": True},
        configure=lambda conn: conn.execute(_SEARCH_PATH),
        open=True,
    )

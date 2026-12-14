from collections.abc import Iterator
from contextlib import contextmanager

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


LEVELS = (1, 2, 3)


@contextmanager
def as_level(
    conn: psycopg.Connection, level: int, settings: dict[str, str] | None = None
) -> Iterator[psycopg.Connection]:
    """A transaction run as the database role of an access level
    (0008_level_roles.sql): row level security then returns only rows that
    level may read, whatever the queries inside ask for, and nothing can be
    written. Queries still filter by level themselves: two defences.

    `settings` are set for the transaction in the same round trip, e.g.
    {"hnsw.iterative_scan": "relaxed_order"}.
    """
    if level not in LEVELS:
        raise ValueError(f"level must be one of {LEVELS}, not {level!r}")
    statements = [sql.SQL("set local role {}").format(sql.Identifier(f"rag_level_{level}"))]
    statements += [
        sql.SQL("set local {} = {}").format(
            sql.SQL(".").join(map(sql.Identifier, name.split("."))), sql.Literal(value)
        )
        for name, value in (settings or {}).items()
    ]
    with conn.transaction():
        conn.execute(sql.SQL("; ").join(statements))
        yield conn


# Tables the API must never change, with the privileges it must not hold:
# what users may read (documents and their tables), who they are, and the
# logs that prove what happened. The API writes the query log, so for that
# one only rewriting it (UPDATE, DELETE) is excess.
_ANY_CHANGE = "INSERT, UPDATE, DELETE"
_GUARDED_TABLES = (
    ("documents", _ANY_CHANGE),
    ("chunks", _ANY_CHANGE),
    ("user_access", _ANY_CHANGE),
    ("query_log", "UPDATE, DELETE"),
    ("data_tables", _ANY_CHANGE),
    ("data_rows", _ANY_CHANGE),
    ("access_log", _ANY_CHANGE),
    ("erasure_log", _ANY_CHANGE),
)


def excess_privileges(conn: psycopg.Connection) -> list[str]:
    """The guarded tables the connection's role could change; empty for the
    rag_api role (0012_api_role.sql), the whole list for the owner."""
    return [
        table
        for table, privileges in _GUARDED_TABLES
        if conn.execute(
            "select has_table_privilege(%s::regclass, %s)", (table, privileges)
        ).fetchone()[0]
    ]

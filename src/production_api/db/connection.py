import psycopg


def connect(conninfo: str) -> psycopg.Connection:
    """Autocommit connection with the rag schema and pgvector on the search path.

    Use `with conn.transaction():` for anything that must be atomic.
    """
    conn = psycopg.connect(conninfo, autocommit=True)
    conn.execute("set search_path = rag, extensions, public")
    return conn

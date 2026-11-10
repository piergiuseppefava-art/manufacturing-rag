"""Apply the SQL files in db/migrations, in name order, once each."""

from importlib.resources import files

import psycopg

MIGRATIONS = files("manufacturing_rag.db") / "migrations"

# Arbitrary constant: serializes concurrent runs (e.g. two instances starting).
_LOCK_ID = 7_301_001


def apply_migrations(conninfo: str) -> list[str]:
    """Apply pending migrations and return the names of those applied."""
    applied = []
    with psycopg.connect(conninfo, autocommit=True) as conn:
        conn.execute("select pg_advisory_lock(%s)", (_LOCK_ID,))
        conn.execute("create schema if not exists rag")
        conn.execute(
            "create table if not exists rag.schema_migrations ("
            " name text primary key,"
            " applied_at timestamptz not null default now())"
        )
        done = {row[0] for row in conn.execute("select name from rag.schema_migrations")}
        pending = sorted(
            (f for f in MIGRATIONS.iterdir() if f.name.endswith(".sql")),
            key=lambda f: f.name,
        )
        for migration in pending:
            if migration.name in done:
                continue
            with conn.transaction():
                conn.execute(migration.read_text())
                conn.execute(
                    "insert into rag.schema_migrations (name) values (%s)",
                    (migration.name,),
                )
            applied.append(migration.name)
    return applied


def main() -> None:
    """Entry point for the `manufacturing-rag-migrate` script."""
    from manufacturing_rag.config import get_settings

    settings = get_settings()
    if settings.supabase_db_url is None:
        raise SystemExit("SUPABASE_DB_URL is not set")
    applied = apply_migrations(settings.supabase_db_url.get_secret_value())
    print("Applied: " + ", ".join(applied) if applied else "Database is up to date")

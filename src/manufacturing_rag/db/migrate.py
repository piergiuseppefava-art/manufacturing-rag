"""Apply the SQL files in db/migrations, in name order, once each."""

import re
from importlib.resources import files

import psycopg

from manufacturing_rag.db.connection import DEFAULT_SCHEMA

MIGRATIONS = files("manufacturing_rag.db") / "migrations"

# Arbitrary constant: serializes concurrent runs (e.g. two instances starting).
_LOCK_ID = 7_301_001

# Lowercase, unquoted Postgres name: safe to put into the SQL text.
SCHEMA_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")

# The migrations are written for the schema "rag". The name stands alone
# ("rag.documents", "schema rag"), never inside a longer word such as
# "manufacturing-rag-audit".
_SCHEMA_IN_SQL = re.compile(r"(?<![\w-])rag(?![\w-])")


def for_schema(migration_sql: str, schema: str) -> str:
    """The migration's SQL with the schema "rag" renamed to `schema`."""
    if schema == DEFAULT_SCHEMA:
        return migration_sql
    return _SCHEMA_IN_SQL.sub(schema, migration_sql)


def apply_migrations(conninfo: str, schema: str = DEFAULT_SCHEMA) -> list[str]:
    """Apply pending migrations to `schema` and return the names of those applied."""
    if not SCHEMA_NAME.match(schema):
        raise ValueError(f"invalid schema name {schema!r}: use lowercase letters, digits and _")
    applied = []
    with psycopg.connect(conninfo, autocommit=True) as conn:
        conn.execute("select pg_advisory_lock(%s)", (_LOCK_ID,))
        conn.execute(f"create schema if not exists {schema}")
        conn.execute(
            f"create table if not exists {schema}.schema_migrations ("
            " name text primary key,"
            " applied_at timestamptz not null default now())"
        )
        done = {row[0] for row in conn.execute(f"select name from {schema}.schema_migrations")}
        pending = sorted(
            (f for f in MIGRATIONS.iterdir() if f.name.endswith(".sql")),
            key=lambda f: f.name,
        )
        for migration in pending:
            if migration.name in done:
                continue
            with conn.transaction():
                conn.execute(for_schema(migration.read_text(), schema))
                conn.execute(
                    f"insert into {schema}.schema_migrations (name) values (%s)",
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
    applied = apply_migrations(settings.supabase_db_url.get_secret_value(), settings.db_schema)
    where = f"schema {settings.db_schema}"
    print(f"Applied to {where}: " + ", ".join(applied) if applied else f"{where} is up to date")

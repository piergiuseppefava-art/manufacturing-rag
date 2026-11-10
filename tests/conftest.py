import os

# Test environment, set before the app reads .env (load_dotenv and
# pydantic-settings never override variables that already exist):
# dummy keys so no real LLM call can happen, no tracing to LangSmith.
os.environ["ANTHROPIC_API_KEY"] = "test-key"
os.environ["OPENAI_API_KEY"] = "test-key"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["APP_ENV"] = "test"
os.environ["RATE_LIMIT"] = "5/minute"


import uuid

import pgserver
import psycopg
import pytest

from manufacturing_rag.db.connection import connect
from manufacturing_rag.db.migrate import apply_migrations


@pytest.fixture(scope="session")
def pg_server(tmp_path_factory):
    """Throwaway local Postgres with pgvector, for the whole test session."""
    server = pgserver.get_server(tmp_path_factory.mktemp("pgdata"), cleanup_mode="stop")
    yield server
    server.cleanup()


@pytest.fixture
def db_uri(pg_server):
    """A fresh, empty database for each test."""
    name = f"test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(pg_server.get_uri(), autocommit=True) as admin:
        admin.execute(f'create database "{name}"')
    yield pg_server.get_uri(database=name)
    with psycopg.connect(pg_server.get_uri(), autocommit=True) as admin:
        admin.execute(f'drop database "{name}" with (force)')


@pytest.fixture
def conn(db_uri):
    """Connection to a fresh database with the RAG schema applied."""
    apply_migrations(db_uri)
    with connect(db_uri) as c:
        yield c

# Centralized Configuration
# Uses pydantic-settings for validated environment variables.
# This is the only place that reads .env.

import os
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_ENVIRONMENTS = ("development", "test", "production")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM Configuration
    anthropic_api_key: SecretStr
    openai_api_key: SecretStr | None = None  # only for gpt-* or text-embedding-* models
    primary_model: str = "claude-sonnet-5-5"
    # Answers when the primary model fails or refuses. Same provider: one key,
    # one vendor receiving the questions; on the evaluation set it answers
    # almost as well as the primary (70 vs 71 of 79).
    fallback_model: str = "claude-haiku-5-5"
    # Same provider as the primary model: user questions go to one vendor only.
    guard_model: str = "claude-haiku-5-5"
    llm_timeout_seconds: float = 60
    llm_max_tokens: int = 16000
    # Claude reasoning effort: "medium" is enough to answer from given passages
    # and keeps latency and cost down (the model default is "high").
    llm_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    max_retries: int = 2
    # Chooses the parameters of counts and sums on data tables (CSV exports)
    # before answering. Only called when the user can read at least one table.
    calculation_model: str = "claude-haiku-5-5"
    calculation_effort: Literal["low", "medium", "high", "xhigh", "max"] = "low"
    # Rewrites a follow-up question ("e sul DX600?") into one that stands on
    # its own, from the previous turns of the conversation. Only called when
    # the conversation has earlier turns. Empty: every question stands alone.
    followup_model: str | None = "claude-haiku-5-5"
    followup_effort: Literal["low", "medium", "high", "xhigh", "max"] = "low"
    # Earlier turns of the conversation the rewriter reads.
    followup_turns: int = Field(default=3, ge=1, le=10)

    # Database (Supabase Postgres with pgvector)
    # The owner's connection: migrations, ingestion, users, erasure, evaluations.
    supabase_db_url: SecretStr | None = None
    # The API's own connection, as the rag_api role (0012_api_role.sql): it
    # reads documents only through the level roles and cannot change them,
    # nor anyone's access level. Required with APP_ENV=production: the API
    # does not start without it. Elsewhere it falls back to SUPABASE_DB_URL.
    api_db_url: SecretStr | None = None
    # Connections the API keeps to the database, at most. A request holds one
    # only for its queries (not while the reranker runs). Keep it within the
    # connection limit of the database plan.
    db_pool_size: int = Field(default=5, ge=1, le=100)
    # Which index to use: "rag" holds the company documents. A benchmark
    # corpus (e.g. the course's Ferrarini company) lives in its own schema so
    # its documents never mix with the company's: DB_SCHEMA=rag_ferrarini.
    db_schema: str = Field(default="rag", pattern=r"^[a-z_][a-z0-9_]{0,62}$")
    # Project URL, e.g. https://<ref>.supabase.co. Derived from
    # SUPABASE_DB_URL when unset; used to verify login tokens.
    supabase_url: str | None = None
    access_cache_seconds: float = 60  # how long a revoked level may still work
    metrics_token: SecretStr | None = None  # /metrics is disabled without it
    # Audit log retention: agree on the period with the data protection officer.
    audit_retention_days: int = 365

    # Embeddings: local model by default, so documents never leave the machine.
    # "text-embedding-*" names select OpenAI instead.
    embedding_model: str = "BAAI/bge-m3"
    embedding_device: str | None = None  # None: pick cuda, mps or cpu
    embedding_batch_size: int = 16

    # Language of the answers when the question has no words that tell it
    # ("pd12011 lead time?"): the language of the company's users.
    answer_default_language: Literal["it", "en"] = "it"

    # Retrieval
    retrieval_candidates: int = 30  # per search method, and passed to the reranker
    retrieval_top_k: int = 5  # passages given to the LLM
    # vector by default: with the reranker it found every required passage in
    # 59/66 questions against 58/66 for hybrid, which in its only difference
    # lost a safety rule to keyword candidates (eval/rapporti/reranker-
    # companybrain-storico-2026-11-12.json). hybrid and keyword stay available.
    retrieval_method: Literal["vector", "hybrid", "keyword"] = "vector"
    # Candidates the HNSW index examines per search. Higher: closer to an
    # exact search, slower. The planner also weighs it: on a small index it
    # picks the exact search, which is cheaper and complete, and moves to HNSW
    # as the index grows (eval/rapporti/inventario-scala-*).
    hnsw_ef_search: int = Field(default=100, ge=10, le=1000)
    # Safety notes attached to what search found (retrieval/safety.py): the
    # safety section of each document, and the manuals' general rules.
    # PostgreSQL regular expressions, case-insensitive. 0 passages: off.
    safety_section_pattern: str = "(sicurezza|safety)"
    safety_manual_pattern: str = "^MAN-"
    safety_max_passages: int = Field(default=3, ge=0, le=10)
    # Second search for replacement parts (retrieval/replacements.py): when a
    # passage naming a part code of the question gives its replacement
    # ("Sostituto: PD-17041"), the question is searched again with the new
    # code. Python regular expressions, case-insensitive. 0 passages: off.
    replacement_labels: str = (
        r"sostituto(?:\s+consigliato)?|sostituito\s+da|equivalente|replaced\s+by|replacement"
    )
    part_code_pattern: str = r"PD[- ]?\d{5}"
    replacement_max_passages: int = Field(default=2, ge=0, le=10)
    # On by default: on the evaluation set it takes hit@5 from 75% to 96%, and
    # Excel rows are rarely found without it. Empty (RERANKER_MODEL=): off.
    reranker_model: str | None = "BAAI/bge-reranker-v2-m3"
    # Searches that may use the local models (embedding, reranker) at once,
    # per process. They run on the CPU: more at a time only makes each one
    # slower. A search that waits longer than inference_wait_seconds for its
    # turn gets 503 "busy, retry shortly" instead of a timeout. Raise it with
    # more cores or a GPU.
    inference_concurrency: int = Field(default=2, ge=1, le=64)
    inference_wait_seconds: float = Field(default=30, gt=0, le=300)

    # Ingestion
    chunk_tokenizer: str = "BAAI/bge-m3"
    chunk_max_tokens: int = 512
    # Join consecutive sections under the same heading into one chunk, up to
    # chunk_max_tokens (ingestion/parsing.py): a resolved case becomes one
    # passage instead of ten (symptom, diagnosis, solution...). Required
    # passages found: 63/66 against 60/66, no question worse
    # (eval/rapporti/sezioni-stesso-titolo-*). Off: one chunk per section.
    # Re-index with --force after changing it.
    chunk_merge_sections: bool = True
    # Read from file names; each pattern has exactly one capture group.
    # The code must open the name, optionally after a type prefix
    # ("SOP-012 ...", "CMP - PD-10012 - ..."): a code merely mentioned in a
    # title ("FAQ - Can PD-10062 replace PD-10061") is not the document's own.
    doc_code_pattern: str = r"^(?:[A-Z]{2,5}\s+-\s+)?([A-Z]{2,5}-\d{2,5})(?!\d)"
    # A letter, a number, or a date-style revision such as "Rev2026-01".
    revision_pattern: str = (
        r"(?i)(?<![A-Za-z])rev(?:isione|ision)?[\s._-]*"
        r"(\d{4}-\d{2}|[A-Z]|\d{1,3})(?![A-Za-z0-9])"
    )

    # Personal data masking. For the LLM: questions sent to external models
    # (set false with a model hosted in-house). In answers: codice fiscale,
    # IBAN and card numbers shown to users.
    mask_pii_for_llm: bool = True
    mask_pii_in_answers: bool = True

    # LangSmith - off unless enabled: traces contain prompts and documents
    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr | None = None
    langsmith_project: str = "manufacturing-rag"

    # Application
    # Production unless stated: a server where APP_ENV was forgotten must not
    # accept development shortcuts.
    # Exactly one of the three: "prod" or "Production" would turn off every
    # check made for production (role, /docs, HSTS) without a word.
    app_env: Literal["development", "test", "production"] = "production"
    # Development only (APP_ENV=development): level for requests without a
    # login token, to try the API without the web app.
    dev_user_level: int | None = Field(default=None, ge=1, le=3)
    # The built web app (web/dist), served at / by the API itself; the page
    # calls the API under /api. Unset: API only (the Docker image sets it).
    web_dir: str | None = None
    host: str = "127.0.0.1"
    port: int = 8000
    log_level: str = "INFO"
    rate_limit: str = "20/minute"
    cache_ttl_seconds: int = 300
    cache_max_entries: int = 1000  # in-memory cache only; Redis uses its maxmemory policy
    # Shared store for the answer cache and the rate limits, e.g.
    # redis://:<password>@redis:6379/0 (rediss:// for TLS). Needed with more
    # than one process or instance: otherwise each keeps its own cache and
    # its own count of requests per user. Unset: both stay in memory.
    redis_url: SecretStr | None = None
    # USD per million tokens, as JSON: {"model": [input, output]}. Unset: the
    # list prices in monitoring.DEFAULT_MODEL_PRICES.
    model_prices: dict[str, tuple[float, float]] | None = None

    @field_validator("app_env", mode="before")
    @classmethod
    def _known_environment(cls, value: object) -> object:
        if value not in APP_ENVIRONMENTS:
            raise ValueError(f"APP_ENV must be development, test or production, not {value!r}")
        return value

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance - loaded once, reused everywhere."""
    return Settings()


def configure_langsmith(settings: Settings) -> None:
    """Export LangSmith settings to the env vars the langsmith SDK reads.

    Must run before the first traced call: the SDK caches these values.
    """
    os.environ["LANGSMITH_TRACING"] = "true" if settings.langsmith_tracing else "false"
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    # Outside development, traces keep timings, errors and models but not the
    # questions, documents and answers.
    hide = "false" if settings.is_development else "true"
    os.environ["LANGSMITH_HIDE_INPUTS"] = hide
    os.environ["LANGSMITH_HIDE_OUTPUTS"] = hide
    if settings.langsmith_api_key is not None:
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key.get_secret_value()

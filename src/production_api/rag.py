# RAG Service
# One question, end to end: input checks -> search within the user's access
# level -> grounded answer -> output checks.

import asyncio
from dataclasses import dataclass, field, replace

from psycopg_pool import ConnectionPool

from production_api.answering.generator import AnswerGenerator, GeneratedAnswer
from production_api.config import Settings
from production_api.db.connection import create_pool
from production_api.ingestion.embeddings import Embedder, build_embedder
from production_api.retrieval.reranker import Reranker, build_reranker
from production_api.retrieval.search import Retriever, supports_iterative_scan
from production_api.security import SecurePipeline


@dataclass(frozen=True)
class RagResult:
    blocked: bool
    answer: GeneratedAnswer | None  # None when blocked
    notes: list[str] = field(default_factory=list)  # security notes, for logs


class RagService:
    def __init__(
        self,
        security: SecurePipeline,
        pool: ConnectionPool,
        embedder: Embedder,
        generator: AnswerGenerator,
        reranker: Reranker | None = None,
        candidates: int = 30,
        top_k: int = 5,
    ):
        self.security = security
        self.pool = pool
        self.embedder = embedder
        self.generator = generator
        self.reranker = reranker
        self.candidates = candidates
        self.top_k = top_k
        with pool.connection() as conn:
            self._iterative_scan = supports_iterative_scan(conn)

    @classmethod
    def from_settings(cls, settings: Settings) -> "RagService":
        """Loads the embedding (and reranker) model: takes seconds, run once."""
        return cls(
            SecurePipeline.from_settings(settings),
            create_pool(settings.supabase_db_url.get_secret_value()),
            build_embedder(settings),
            AnswerGenerator.from_settings(settings),
            build_reranker(settings),
            settings.retrieval_candidates,
            settings.retrieval_top_k,
        )

    def close(self) -> None:
        self.pool.close()

    async def ask(self, question: str, user_level: int) -> RagResult:
        """Raises GuardUnavailable if the input cannot be checked."""
        checked = await self.security.check_input(question)
        if checked.blocked:
            return RagResult(True, None, checked.notes)

        # Embedding and database calls are blocking: keep them off the event loop.
        # Search is local, so it uses the question as asked; the model gets
        # the version prepared for external services.
        passages = await asyncio.to_thread(self._search, checked.text, user_level)
        answer = await self.generator.answer(checked.llm_text, passages)

        text, output_notes = self.security.check_output(answer.text)
        return RagResult(False, replace(answer, text=text), checked.notes + output_notes)

    async def index_version(self) -> str:
        """Changes whenever a document is added, changed, reclassified or removed."""
        return await asyncio.to_thread(self._index_version)

    async def ping(self) -> None:
        await asyncio.to_thread(self._ping)

    def _search(self, question: str, user_level: int):
        with self.pool.connection() as conn:
            retriever = Retriever(
                conn, self.embedder, self.reranker, self.candidates, self.top_k,
                iterative_scan=self._iterative_scan,
            )
            return retriever.search(question, user_level)

    def _index_version(self) -> str:
        with self.pool.connection() as conn:
            return str(conn.execute("select version from index_version").fetchone()[0])

    def _ping(self) -> None:
        with self.pool.connection() as conn:
            conn.execute("select 1")

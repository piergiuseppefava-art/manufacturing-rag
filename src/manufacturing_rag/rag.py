# RAG Service
# One question, end to end: input checks -> search within the user's access
# level -> grounded answer -> output checks.

import asyncio
import logging
import threading
from dataclasses import dataclass, field, replace

from psycopg_pool import ConnectionPool

from manufacturing_rag.answering.calculations import CalculationPlanner, run_calculations
from manufacturing_rag.answering.followup import FollowUpRewriter
from manufacturing_rag.answering.generator import AnswerGenerator, GeneratedAnswer
from manufacturing_rag.audit import Turn
from manufacturing_rag.config import Settings
from manufacturing_rag.db.connection import create_pool
from manufacturing_rag.ingestion.embeddings import Embedder, build_embedder
from manufacturing_rag.retrieval.replacements import ReplacementSearch
from manufacturing_rag.retrieval.reranker import Reranker, build_reranker
from manufacturing_rag.retrieval.safety import SafetyRules
from manufacturing_rag.retrieval.search import Passage, Retriever, supports_iterative_scan
from manufacturing_rag.retrieval.tables import TableInfo, readable_tables
from manufacturing_rag.security import GuardVerdict, SecurePipeline

logger = logging.getLogger(__name__)


async def _cancel(task: asyncio.Task) -> None:
    """Cancel a task and wait for it to end.

    asyncio.wait does not raise the task's outcome, but still lets a
    cancellation of the caller itself (client gone) propagate.
    """
    task.cancel()
    await asyncio.wait({task})
    if not task.cancelled():
        task.exception()  # retrieved, so asyncio does not report it as lost


class ServiceBusy(Exception):
    """Every slot for the local models is taken and none freed up in time:
    the caller should retry shortly (the API answers 503)."""


class InferenceSlots:
    """At most `limit` searches use the local models (embedding, reranker) at
    once. They run on the CPU: past a few at a time each one only gets
    slower, and with enough of them every request times out. A search that
    waits longer than `wait_seconds` for a slot raises ServiceBusy instead.

    A thread semaphore, not an asyncio one: the searches run in worker
    threads, and evaluations call search() without an event loop."""

    def __init__(self, limit: int = 2, wait_seconds: float = 30):
        if limit < 1:
            raise ValueError("limit must be at least 1")
        self.limit = limit
        self.wait_seconds = wait_seconds
        self._slots = threading.BoundedSemaphore(limit)

    def __enter__(self) -> "InferenceSlots":
        if not self._slots.acquire(timeout=self.wait_seconds):
            raise ServiceBusy(f"all {self.limit} inference slots busy for {self.wait_seconds:g} s")
        return self

    def __exit__(self, *exc) -> None:
        self._slots.release()


async def _first_unsafe(checks: list) -> GuardVerdict:
    """Run the guard checks together: the first unsafe verdict, or a safe
    one when all agree. A failing check cancels the others and raises."""
    tasks = [asyncio.ensure_future(check) for check in checks]
    try:
        verdicts = await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            if not task.done():
                await _cancel(task)
        raise
    return next((v for v in verdicts if not v.safe), verdicts[0])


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
        planner: CalculationPlanner | None = None,
        method: str = "vector",
        ef_search: int = 100,
        safety: SafetyRules | None = None,
        replacements: ReplacementSearch | None = None,
        rewriter: FollowUpRewriter | None = None,
        slots: InferenceSlots | None = None,
    ):
        self.security = security
        self.pool = pool
        self.embedder = embedder
        self.generator = generator
        self.reranker = reranker
        self.candidates = candidates
        self.top_k = top_k
        self.planner = planner  # None: no counts or sums on data tables
        self.method = method  # vector, hybrid or keyword (retrieval.search.METHODS)
        self.ef_search = ef_search
        self.safety = safety or SafetyRules()
        self.replacements = replacements or ReplacementSearch()
        self.rewriter = rewriter  # None: follow-up questions are not rewritten
        self.slots = slots or InferenceSlots()
        with pool.connection() as conn:
            self._iterative_scan = supports_iterative_scan(conn)

    @classmethod
    def from_settings(cls, settings: Settings, conninfo: str | None = None) -> "RagService":
        """Loads the embedding (and reranker) model: takes seconds, run once.

        `conninfo`: the database connection, SUPABASE_DB_URL by default."""
        conninfo = conninfo or settings.supabase_db_url.get_secret_value()
        return cls(
            SecurePipeline.from_settings(settings),
            create_pool(conninfo, max_size=settings.db_pool_size, schema=settings.db_schema),
            build_embedder(settings),
            AnswerGenerator.from_settings(settings),
            build_reranker(settings),
            settings.retrieval_candidates,
            settings.retrieval_top_k,
            CalculationPlanner.from_settings(settings),
            settings.retrieval_method,
            settings.hnsw_ef_search,
            SafetyRules(
                settings.safety_section_pattern,
                settings.safety_manual_pattern,
                settings.safety_max_passages,
            ),
            ReplacementSearch(
                settings.replacement_labels,
                settings.part_code_pattern,
                settings.replacement_max_passages,
            ),
            FollowUpRewriter.from_settings(settings),
            InferenceSlots(settings.inference_concurrency, settings.inference_wait_seconds),
        )

    def close(self) -> None:
        self.pool.close()

    async def standalone_question(self, question: str, history: list[Turn]) -> str:
        """The question as it stands on its own, given the earlier turns of
        its conversation; the question itself when there is nothing to do.

        Left as typed when the input checks would block it (ask() blocks it
        next) or when it contains personal data: the rewriter is an external
        model, and search must run on the original. If the rewriter fails,
        the question is answered as typed rather than not at all.
        """
        if not history or self.rewriter is None:
            return question
        checked = self.security.prepare_input(question)
        if checked.blocked or checked.llm_text != checked.text:
            return question
        try:
            standalone = await self.rewriter.rewrite(checked.text, history)
        except Exception:
            logger.exception("follow-up rewriter failed: question answered as typed")
            return question
        # Unchanged apart from sanitizing: the question as typed.
        return question if standalone == checked.text else standalone

    async def ask(self, question: str, user_level: int, original: str | None = None) -> RagResult:
        """Answer `question` for a user of `user_level`.

        `original`: the message as the user typed it, when `question` is its
        rewrite from the conversation (standalone_question). The guard then
        checks both: the rewriter is a model, and its output may have lost
        what made the message unsafe.

        Raises GuardUnavailable if the input cannot be checked, and
        ServiceBusy when the local models stay busy too long.
        """
        checked = self.security.prepare_input(question)
        if checked.blocked:
            return RagResult(True, None, checked.notes)
        to_guard = [checked.llm_text]
        if original is not None and original != question:
            typed = self.security.prepare_input(original)
            if typed.blocked:
                return RagResult(True, None, typed.notes)
            to_guard.append(typed.llm_text)

        # The guard (about a second) runs alongside search and generation
        # instead of before them. An answer to a question the guard blocks is
        # discarded, or cancelled if still being generated: it never reaches
        # the user. The cost: blocked questions may still pay for a generation.
        answering = asyncio.create_task(self._answer(checked.text, checked.llm_text, user_level))
        try:
            verdict = await _first_unsafe([self.security.guard.check(t) for t in to_guard])
        except BaseException:
            await _cancel(answering)
            raise
        if not verdict.safe:
            await _cancel(answering)
            return RagResult(True, None, [*checked.notes, f"Guard blocked: {verdict.reason}"])

        answer = await answering
        text, output_notes = self.security.check_output(answer.text)
        return RagResult(False, replace(answer, text=text), checked.notes + output_notes)

    async def _answer(self, search_text: str, llm_text: str, user_level: int) -> GeneratedAnswer:
        # Embedding and database calls are blocking: keep them off the event loop.
        # Search is local, so it uses the question as asked; the model gets
        # the version prepared for external services.
        searching = asyncio.to_thread(self._search, search_text, user_level)
        tables = await asyncio.to_thread(self._tables, user_level) if self.planner else []
        if not tables:
            return await self.generator.answer(llm_text, await searching)

        # A model picks the counts and sums the question needs while the search
        # runs; the results come first among the sources.
        passages, requests = await asyncio.gather(searching, self._plan(llm_text, tables))
        computed = await asyncio.to_thread(self._calculate, requests, user_level, tables)
        return await self.generator.answer(llm_text, computed + passages)

    async def _plan(self, question: str, tables: list[TableInfo]) -> list[dict]:
        try:
            return await self.planner.plan(question, tables)
        except Exception:  # answer from the documents, without calculations
            logger.exception("calculation planner failed")
            return []

    async def index_version(self) -> str:
        """Changes whenever a document is added, changed, reclassified or removed."""
        return await asyncio.to_thread(self._index_version)

    async def ping(self) -> None:
        await asyncio.to_thread(self._ping)

    def search(self, question: str, user_level: int) -> list[Passage]:
        """The passages the model would receive for this question (blocking):
        for evaluations, which compare what search finds."""
        return self._search(question, user_level)

    def _search(self, question: str, user_level: int):
        """Raises ServiceBusy when no inference slot frees up in time."""
        with self.slots:
            return self._search_in_slot(question, user_level)

    def _search_in_slot(self, question: str, user_level: int):
        # The retriever takes a connection from the pool only for its queries:
        # none is held while the reranker runs, so another request can search.
        retriever = Retriever(
            self.pool,
            self.embedder,
            self.reranker,
            self.candidates,
            self.top_k,
            iterative_scan=self._iterative_scan,
            method=self.method,
            ef_search=self.ef_search,
        )
        # Embedded once, before any connection is taken: the search and the
        # safety notes both use this vector.
        vector = self.embedder.embed_query(question)
        passages = retriever.search(question, user_level, vector=vector)
        # Replacement parts first: their documents may carry safety notes too.
        passages = self.replacements.extend(
            lambda q, level: retriever.search(q, level, top_k=self.replacements.candidates),
            question,
            passages,
            user_level,
        )
        with self.pool.connection() as conn:
            return self.safety.attach(
                conn, self.embedder, question, passages, user_level, vector=vector
            )

    def _tables(self, user_level: int) -> list[TableInfo]:
        with self.pool.connection() as conn:
            return readable_tables(conn, user_level)

    def _calculate(
        self, requests: list[dict], user_level: int, tables: list[TableInfo]
    ) -> list[Passage]:
        if not requests:
            return []
        with self.pool.connection() as conn:
            passages, notes = run_calculations(conn, requests, user_level, tables)
        for note in notes:
            logger.warning(note)
        return passages

    def _index_version(self) -> str:
        with self.pool.connection() as conn:
            return str(conn.execute("select version from index_version").fetchone()[0])

    def _ping(self) -> None:
        with self.pool.connection() as conn:
            conn.execute("select 1")

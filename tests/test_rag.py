import pytest

from production_api.answering.generator import Citation, GeneratedAnswer
from production_api.db.connection import create_pool
from production_api.ingestion.parsing import Chunk
from production_api.ingestion.store import DocumentVersion, save_version
from production_api.rag import RagService
from production_api.security import GuardVerdict, SecurePipeline
from tests.fakes import BagOfWordsEmbedder


class FakeGuard:
    def __init__(self, safe=True):
        self.safe = safe

    async def check(self, text):
        return GuardVerdict(safe=self.safe, reason="" if self.safe else "harmful")


class RecordingGenerator:
    """Answers by citing every passage it receives, and records them."""

    def __init__(self, text="Vedi i documenti [1]."):
        self.text = text
        self.received = []
        self.questions = []

    async def answer(self, question, passages):
        self.questions.append(question)
        self.received.append(passages)
        citations = [Citation(i, p) for i, p in enumerate(passages, start=1)]
        return GeneratedAnswer("answered", self.text, citations, "fake-model")


def add_document(conn, name, text, levels):
    embedder = BagOfWordsEmbedder()
    chunk = Chunk(content=text, section=None, page_start=1, page_end=1, token_count=5)
    version = DocumentVersion(
        source="filesystem", source_id=f"/docs/{name}.pdf", title=name,
        content_hash=name, allowed_levels=levels,
    )
    return save_version(conn, version, [chunk], embedder.embed_documents([text]), embedder.model_name)


@pytest.fixture
def make_service(conn, db_uri):
    pools = []

    def make(guard=None, generator=None):
        pool = create_pool(db_uri, max_size=2)
        pools.append(pool)
        return RagService(
            SecurePipeline(guard or FakeGuard()), pool, BagOfWordsEmbedder(),
            generator or RecordingGenerator(),
        )

    yield make
    for pool in pools:
        pool.close()


@pytest.fixture
def documents(conn):
    add_document(conn, "manuale-produzione", "Allarme E-4521 pressione olio pressa", [1])
    add_document(conn, "progetto-ricerca", "Allarme prototipo pressa sperimentale", [2])


@pytest.mark.parametrize("level, visible", [(1, {"manuale-produzione"}), (2, {"progetto-ricerca"}),
                                            (3, {"manuale-produzione", "progetto-ricerca"})])
@pytest.mark.anyio
async def test_only_passages_of_the_user_level_reach_the_model(make_service, documents, level, visible):
    generator = RecordingGenerator()
    result = await make_service(generator=generator).ask("Allarme pressa", level)

    assert not result.blocked
    assert {p.title for p in generator.received[0]} == visible


@pytest.mark.anyio
async def test_blocked_question_never_reaches_search_or_model(make_service, documents):
    generator = RecordingGenerator()
    result = await make_service(FakeGuard(safe=False), generator).ask("Allarme pressa", 3)

    assert result.blocked and result.answer is None
    assert generator.received == []


@pytest.mark.anyio
async def test_output_check_runs_on_the_answer(make_service, documents):
    generator = RecordingGenerator("Bonifico su IT60X0542811101000000123456 [1].")
    result = await make_service(generator=generator).ask("Allarme pressa", 1)

    assert result.answer.text == "Bonifico su [IBAN REDACTED] [1]."
    assert result.answer.citations  # sources are kept


@pytest.mark.anyio
async def test_search_uses_the_question_as_asked_and_the_model_the_masked_one(conn, make_service):
    add_document(conn, "fornitori", "Referente qualità: mario.rossi@fornitore.it", [1])
    generator = RecordingGenerator()
    await make_service(generator=generator).ask("Chi è mario.rossi@fornitore.it?", 1)

    assert [p.title for p in generator.received[0]] == ["fornitori"]  # found by the email
    assert generator.questions == ["Chi è [EMAIL REDACTED]?"]


@pytest.mark.anyio
async def test_index_version_changes_with_every_document_change(conn, make_service, documents):
    service = make_service()
    versions = [await service.index_version()]

    assert await service.index_version() == versions[0]  # stable while nothing changes

    add_document(conn, "nuovo", "Nuova procedura", [1])
    versions.append(await service.index_version())
    conn.execute("update documents set allowed_levels = '{1,2}' where title = 'nuovo'")
    versions.append(await service.index_version())
    conn.execute("update documents set status = 'archived' where title = 'nuovo'")
    versions.append(await service.index_version())
    conn.execute("delete from documents where title = 'nuovo'")
    versions.append(await service.index_version())

    assert len(set(versions)) == len(versions)


@pytest.mark.anyio
async def test_ping_and_close(make_service, documents):
    service = make_service()
    await service.ping()
    service.close()

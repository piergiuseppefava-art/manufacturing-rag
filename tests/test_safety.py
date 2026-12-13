"""Safety notes attached to what search found (retrieval/safety.py)."""

import pytest

from manufacturing_rag.ingestion.parsing import Chunk
from manufacturing_rag.ingestion.store import DocumentVersion, save_version
from manufacturing_rag.retrieval.safety import SafetyRules
from manufacturing_rag.retrieval.search import Retriever
from tests.fakes import BagOfWordsEmbedder

EMBEDDER = BagOfWordsEmbedder()


def add(conn, name, code, sections, levels=(1, 2)):
    chunks = [Chunk(f"{name}\n{text}", section, None, None, 10) for section, text in sections]
    save_version(
        conn,
        DocumentVersion("filesystem", f"/docs/{name}.md", name, name, list(levels), doc_code=code),
        chunks,
        EMBEDDER.embed_documents([c.content for c in chunks]),
        EMBEDDER.model_name,
    )


@pytest.fixture
def library(conn):
    add(
        conn,
        "PRO fasi quadro",
        "PRO-001",
        [
            (
                "Passi",
                "misurare le tre fasi in ingresso al sezionatore, poi controllare i fusibili",
            ),
            ("Attenzione / sicurezza", "quadro in tensione: DPI elettrici e abilitazione PES"),
        ],
    )
    add(
        conn,
        "CASO fusibile",
        None,
        [("Diagnosi", "fusibile di linea saltato nel quadro, fase mancante")],
    )
    add(
        conn,
        "MAN-400 manuale",
        "MAN-400",
        [
            ("1 Dati tecnici", "elettromandrino 15 kW, potenza installata 32 kVA"),
            ("2. Sicurezza", "bloccare il sezionatore con il lucchetto e attendere 5 minuti"),
        ],
    )
    add(
        conn,
        "MAN-900 riservato",
        "MAN-900",
        [("Sicurezza", "riservata: tre fasi sezionatore fusibili, lucchetto")],
        levels=(),
    )


DEFAULT = SafetyRules()


def found(conn, question, level=1, rules=DEFAULT):
    passages = Retriever(conn, EMBEDDER, top_k=1, method="keyword").search(question, level)
    return [(p.title, p.section) for p in rules.attach(conn, EMBEDDER, question, passages, level)]


def test_procedure_brings_its_safety_note_and_the_general_rule(conn, library):
    assert found(conn, "tre fasi sezionatore fusibili") == [
        ("PRO fasi quadro", "Passi"),
        ("MAN-400 manuale", "2. Sicurezza"),
        ("PRO fasi quadro", "Attenzione / sicurezza"),
    ]


def test_technical_value_from_a_manual_brings_nothing(conn, library):
    assert found(conn, "potenza installata kVA") == [("MAN-400 manuale", "1 Dati tecnici")]


def test_note_without_a_safety_section_brings_nothing(conn, library):
    assert found(conn, "fusibile di linea saltato fase mancante") == [("CASO fusibile", "Diagnosi")]


def test_safety_rules_of_a_document_the_user_may_not_read_never_come(conn, library):
    titles = [t for t, _ in found(conn, "tre fasi sezionatore fusibili", level=2)]
    assert "MAN-900 riservato" not in titles
    assert "MAN-900 riservato" in [t for t, _ in found(conn, "tre fasi sezionatore fusibili", 3)]


def test_limit_and_switch(conn, library):
    assert len(found(conn, "tre fasi sezionatore fusibili", rules=SafetyRules(max_passages=1))) == 2
    assert found(conn, "tre fasi sezionatore fusibili", rules=SafetyRules(max_passages=0)) == [
        ("PRO fasi quadro", "Passi")
    ]


def test_nothing_is_added_twice(conn, library):
    passages = Retriever(conn, EMBEDDER, top_k=5, method="keyword").search(
        "tre fasi sezionatore fusibili DPI abilitazione", 1
    )
    attached = SafetyRules().attach(conn, EMBEDDER, "tre fasi", passages, 1)
    ids = [p.chunk_id for p in attached]
    assert len(ids) == len(set(ids))


# === The question's vector: computed once, outside any connection ===


class NoEmbedding(BagOfWordsEmbedder):
    def embed_query(self, text):
        raise AssertionError("the question's vector was computed again")


def test_the_vector_of_the_search_is_used(conn, library):
    question = "tre fasi sezionatore fusibili"
    passages = Retriever(conn, EMBEDDER, top_k=1, method="keyword").search(question, 1)
    vector = EMBEDDER.embed_query(question)
    attached = SafetyRules().attach(conn, NoEmbedding(), question, passages, 1, vector=vector)
    assert ("MAN-400 manuale", "2. Sicurezza") in [(p.title, p.section) for p in attached]


class WatchingEmbedder(BagOfWordsEmbedder):
    """Records, for each question embedded, how many pool connections were
    in use at that moment."""

    def __init__(self):
        self.pool = None
        self.in_use = []

    def embed_query(self, text):
        stats = self.pool.get_stats()
        self.in_use.append(stats["pool_size"] - stats["pool_available"])
        return super().embed_query(text)


def test_the_service_embeds_the_question_once_and_outside_a_connection(conn, db_uri, library):
    from manufacturing_rag.db.connection import create_pool
    from manufacturing_rag.rag import RagService
    from manufacturing_rag.security import SecurePipeline
    from tests.test_rag import FakeGuard, RecordingGenerator

    embedder = WatchingEmbedder()
    pool = create_pool(db_uri, max_size=2)
    embedder.pool = pool
    try:
        service = RagService(SecurePipeline(FakeGuard()), pool, embedder, RecordingGenerator())
        passages = service.search("tre fasi sezionatore fusibili", 1)
    finally:
        pool.close()

    assert any(p.section == "2. Sicurezza" for p in passages)  # the general rule was looked up
    assert embedder.in_use == [0]

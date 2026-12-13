import pytest

from manufacturing_rag.ingestion.parsing import Chunk
from manufacturing_rag.ingestion.store import DocumentVersion, save_version
from manufacturing_rag.retrieval.search import Retriever
from tests.fakes import BagOfWordsEmbedder, ConstantEmbedder, LookupEmbedder

MANUALE = [
    "Lubrificare le guide della pressa con grasso al litio ogni 500 ore",
    "Coppia di serraggio vite M10: 49 Nm",
    "Allarme E-4521: pressione olio insufficiente",
    "Allarme E-4522: temperatura motore elevata",
]


def add_document(conn, name, texts, levels, embedder, model=None, **metadata):
    chunks = [
        Chunk(
            content=text,
            section=f"Sezione {i + 1}",
            page_start=i + 1,
            page_end=i + 1,
            token_count=len(text.split()),
        )
        for i, text in enumerate(texts)
    ]
    version = DocumentVersion(
        source="filesystem",
        source_id=f"/docs/{name}.pdf",
        title=name,
        content_hash=f"{name}-{hash(tuple(texts))}",
        allowed_levels=list(levels),
        **metadata,
    )
    return save_version(
        conn, version, chunks, embedder.embed_documents(texts), model or embedder.model_name
    )


@pytest.fixture
def library(conn):
    """Four documents, one per access combination. Returns the embedder factory."""

    def build(embedder):
        add_document(conn, "manuale", MANUALE, [1], embedder, doc_code="SOP-012", revision="C")
        add_document(conn, "ricerca", ["Prototipo stampo in materiale composito"], [2], embedder)
        add_document(
            conn, "emergenza", ["Emergenza: premere il pulsante di arresto"], [1, 2], embedder
        )
        add_document(
            conn, "contratto", ["Contratto integrativo e premi di produzione"], [], embedder
        )
        return embedder

    return build


def titles(passages):
    return [p.title for p in passages]


# === Relevance ===


def test_vector_search_finds_relevant_passage(conn, library):
    embedder = library(BagOfWordsEmbedder())
    passages = Retriever(conn, embedder).search("con quale grasso lubrificare le guide?", 1)

    assert "grasso al litio" in passages[0].content


def test_keyword_search_finds_exact_code(conn, library):
    # Constant vectors: only keyword search can single out the right alarm.
    embedder = library(ConstantEmbedder())
    passages = Retriever(conn, embedder, method="hybrid").search("E-4521", 1)

    assert passages[0].content == "Allarme E-4521: pressione olio insufficiente"


def test_exact_code_match_wins_a_tie_between_methods(conn):
    # Vector search prefers the E-4521 passage, keyword search the E-4621 one:
    # the fused scores are equal and the exact code match must win.
    near, far = [1.0, 0.0] + [0.0] * 1022, [0.6, 0.8] + [0.0] * 1022
    a = "Allarme E-4521: pressione olio insufficiente"
    b = "Allarme E-4621: pressione olio insufficiente"
    query = "Allarme E-4621"
    embedder = LookupEmbedder({a: near, b: far, query: near})
    add_document(conn, "pressa-3", [a], [1], embedder)
    add_document(conn, "pressa-4", [b], [1], embedder)

    passages = Retriever(conn, embedder, method="hybrid").search(query, 1)

    assert passages[0].title == "pressa-4"
    assert passages[0].score == passages[1].score


def test_query_of_only_common_words_still_searches_by_meaning(conn, library):
    embedder = library(BagOfWordsEmbedder())
    passages = Retriever(conn, embedder).search("che cosa è", 1)

    assert passages  # no keyword terms left, vector search still answers


def test_passage_carries_citation_metadata(conn, library):
    embedder = library(BagOfWordsEmbedder())
    top = Retriever(conn, embedder).search("coppia di serraggio vite M10", 1)[0]

    assert (top.title, top.doc_code, top.revision) == ("manuale", "SOP-012", "C")
    assert (top.section, top.page_start, top.page_end) == ("Sezione 2", 2, 2)
    assert top.source_id == "/docs/manuale.pdf"


def test_top_k_limits_results(conn, library):
    embedder = library(ConstantEmbedder())
    assert len(Retriever(conn, embedder, top_k=2).search("documento", 3)) == 2


# === Access and validity ===


@pytest.mark.parametrize(
    "user_level, visible",
    [
        (1, {"manuale", "emergenza"}),
        (2, {"ricerca", "emergenza"}),
        (3, {"manuale", "ricerca", "emergenza", "contratto"}),
        (4, set()),
        (None, set()),
    ],
)
def test_users_only_see_documents_of_their_level(conn, library, user_level, visible):
    embedder = library(ConstantEmbedder())
    passages = Retriever(conn, embedder, top_k=50).search("documento", user_level)

    assert set(titles(passages)) == visible


def test_keyword_search_also_respects_access(conn, library):
    embedder = library(ConstantEmbedder())
    passages = Retriever(conn, embedder, top_k=50).search("contratto integrativo premi", 1)

    assert "contratto" not in titles(passages)


@pytest.mark.parametrize("status", ["superseded", "archived"])
def test_documents_no_longer_in_force_are_excluded(conn, library, status):
    embedder = library(BagOfWordsEmbedder())
    conn.execute("update documents set status = %s where title = 'manuale'", (status,))
    passages = Retriever(conn, embedder, top_k=50).search("Allarme E-4521", 3)

    assert "manuale" not in titles(passages)


def test_chunks_from_another_embedding_model_are_excluded(conn, library):
    embedder = library(BagOfWordsEmbedder())
    add_document(
        conn, "vecchio", ["Allarme E-4521 vecchia procedura"], [1], embedder, model="old-model"
    )
    passages = Retriever(conn, embedder, top_k=50).search("Allarme E-4521", 3)

    assert "vecchio" not in titles(passages)


# === Reranker ===


class FavoursWord:
    """Scores passages by whether they contain one word."""

    def __init__(self, word):
        self.word = word
        self.calls = []

    def score(self, query, passages):
        self.calls.append(len(passages))
        return [1.0 if self.word in p else 0.0 for p in passages]


def test_reranker_decides_final_order(conn, library):
    embedder = library(BagOfWordsEmbedder())
    reranker = FavoursWord("temperatura")
    passages = Retriever(conn, embedder, reranker, top_k=2).search("Allarme E-4521", 1)

    assert passages[0].content == "Allarme E-4522: temperatura motore elevata"
    assert passages[0].score == 1.0
    assert len(passages) == 2
    assert reranker.calls[0] > 2  # it saw all candidates, not just the top 2


def test_with_a_pool_the_connection_is_free_while_the_reranker_runs(db_uri, conn, library):
    """The reranker takes seconds and needs no database: another request
    must be able to search meanwhile."""
    from manufacturing_rag.db.connection import create_pool

    embedder = library(BagOfWordsEmbedder())
    pool = create_pool(db_uri, max_size=1)

    class NeedsTheConnection(FavoursWord):
        def score(self, query, passages):
            with pool.connection(timeout=1) as other:  # the only one in the pool
                other.execute("select 1")
            return super().score(query, passages)

    try:
        passages = Retriever(pool, embedder, NeedsTheConnection("temperatura"), top_k=2).search(
            "Allarme E-4521", 1
        )
    finally:
        pool.close()

    assert passages[0].content == "Allarme E-4522: temperatura motore elevata"


# === Default method ===


def test_the_retriever_default_is_the_service_default():
    """The comments of search.py describe one default: Retriever, the
    setting RETRIEVAL_METHOD and DEFAULT_METHOD must not drift apart."""
    import inspect

    from manufacturing_rag.config import Settings
    from manufacturing_rag.retrieval.search import DEFAULT_METHOD, METHODS

    default = inspect.signature(Retriever).parameters["method"].default
    assert default == DEFAULT_METHOD == Settings.model_fields["retrieval_method"].default
    assert DEFAULT_METHOD in METHODS


# === Reranker setting ===


def test_reranker_is_on_by_default_and_an_empty_setting_turns_it_off(monkeypatch):
    from manufacturing_rag.config import Settings
    from manufacturing_rag.retrieval.reranker import build_reranker

    monkeypatch.delenv("RERANKER_MODEL", raising=False)
    assert Settings(_env_file=None).reranker_model == "BAAI/bge-reranker-v2-m3"

    monkeypatch.setenv("RERANKER_MODEL", "")
    assert build_reranker(Settings(_env_file=None)) is None


# === Single method (course lesson 2.7: compare methods) ===


def test_keyword_only_returns_just_passages_with_the_words(conn, library):
    embedder = library(BagOfWordsEmbedder())
    passages = Retriever(conn, embedder, method="keyword", top_k=10).search("E-4521", 1)

    assert [p.content for p in passages] == ["Allarme E-4521: pressione olio insufficiente"]


def test_vector_only_ignores_exact_words(conn, library):
    # Constant vectors: every chunk is equally near, so the keyword match
    # cannot be singled out without keyword search.
    embedder = library(ConstantEmbedder())
    hybrid = Retriever(conn, embedder, method="hybrid", top_k=10).search("E-4521", 1)
    vector = Retriever(conn, embedder, method="vector", top_k=10).search("E-4521", 1)

    assert hybrid[0].content == "Allarme E-4521: pressione olio insufficiente"
    assert len(vector) == len(hybrid)  # all readable chunks, none favoured by the code


def test_single_method_keeps_access_rules(conn, library):
    embedder = library(BagOfWordsEmbedder())
    for method in ("vector", "keyword"):
        passages = Retriever(conn, embedder, method=method, top_k=10).search(
            "contratto integrativo premi", 1
        )
        assert "contratto" not in titles(passages)


def test_unknown_method_is_refused(conn):
    with pytest.raises(ValueError):
        Retriever(conn, BagOfWordsEmbedder(), method="bm25", iterative_scan=False)

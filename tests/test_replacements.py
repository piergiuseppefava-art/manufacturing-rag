"""Second search for replacement parts (retrieval/replacements.py)."""

import pytest

from manufacturing_rag.ingestion.parsing import Chunk
from manufacturing_rag.ingestion.store import DocumentVersion, save_version
from manufacturing_rag.retrieval.replacements import ReplacementSearch, normalize_code
from manufacturing_rag.retrieval.search import Passage, Retriever
from tests.fakes import BagOfWordsEmbedder

EMBEDDER = BagOfWordsEmbedder()
RULES = ReplacementSearch()


def passage(chunk_id: int, content: str, document: int | None = None) -> Passage:
    return Passage(
        chunk_id,
        chunk_id if document is None else document,
        "doc",
        None,
        None,
        f"/d/{chunk_id}.md",
        None,
        None,
        None,
        None,
        content,
        0.0,
    )


OBSOLETE = passage(
    1,
    "Codice obsoleto: PD-17040 · Descrizione: Relè termico serie precedente"
    " · Sostituto: PD-17041 · Obsoleto dal: 01/01/2025",
)
STOCK_NEW = passage(2, "Codice: PD 17041 · Descrizione: Relè termico · Giacenza Sede: 4")
STOCK_OLD = passage(3, "Codice: PD-17040 · Giacenza Sede: 5 · Note: obsoleto, non riordinare")
OTHER = passage(4, "Codice: PD-12030 · Scorta minima: 4")


class FakeSearch:
    def __init__(self, results):
        self.results, self.queries = results, []

    def __call__(self, query, user_level):
        self.queries.append((query, user_level))
        return self.results


def test_codes_are_the_same_whatever_the_separator():
    assert normalize_code("PD-17041") == normalize_code("pd 17041") == normalize_code("PD17041")


@pytest.mark.parametrize(
    "text",
    [
        "Codice obsoleto: PD-17040 · Sostituto: PD-17041",
        "PD-17040 · Stato: Obsoleto · Sostituito da: PD-17041 · Unità: pz",
        "CMP - PD-17040\nObsoleto. Sostituto consigliato: [[CMP - PD-17041 - Relè termico]], a",
        "Codice: PD-17040 · Equivalente: PD-17041 · Stato equivalenza: Conferma",
    ],
)
def test_replacement_is_read_from_rows_and_notes(text):
    assert RULES.replacements("Il PD-17040 è obsoleto?", [passage(1, text)]) == {
        "PD-17040": "PD-17041"
    }


def test_only_a_passage_naming_a_code_of_the_question_counts():
    # The obsolescence row of another part says nothing about this question.
    assert RULES.replacements("Quanti PD-12030 abbiamo?", [OBSOLETE]) == {}
    assert RULES.replacements("Che relè monto?", [OBSOLETE]) == {}


def test_a_replacement_already_in_the_question_needs_no_second_search():
    assert RULES.replacements("Posso montare il PD-17041 al posto del PD-17040?", [OBSOLETE]) == {}


def test_machine_names_and_revisions_are_not_part_codes():
    row = passage(
        1, "ERP-001 Rev2026 · Codice: PD-17040 · Macchine: DX400 · Sostituito da: PD-17041"
    )
    assert RULES.replacements("Che relè monto sul DX400?", [row]) == {}


def test_second_search_uses_the_replacement_and_adds_only_its_passages():
    search = FakeSearch([OBSOLETE, OTHER, STOCK_NEW, STOCK_OLD])
    question = "Il relè PD-17040 è obsoleto: con cosa lo sostituisco e quanti ne abbiamo?"
    result = RULES.extend(search, question, [OBSOLETE, STOCK_OLD], user_level=2)
    assert search.queries == [
        ("Il relè PD-17041 è obsoleto: con cosa lo sostituisco e quanti ne abbiamo?", 2)
    ]
    # OBSOLETE is already there; OTHER does not name PD-17041.
    assert [p.chunk_id for p in result] == [1, 3, 2]


def test_at_most_max_passages_are_added():
    more = [passage(10 + i, f"PD-17041 nota {i}") for i in range(5)]
    result = ReplacementSearch(max_passages=2).extend(
        FakeSearch(more), "PD-17040 obsoleto?", [OBSOLETE], 1
    )
    assert [p.chunk_id for p in result] == [1, 10, 11]


def test_a_passage_is_about_its_first_part_code():
    assert RULES.subject(OBSOLETE) == "PD17040"
    assert RULES.subject(STOCK_NEW) == "PD17041"
    assert RULES.subject(passage(9, "Allarme 4030: controllare il quadro")) is None


def test_a_passage_merely_listing_the_old_code_does_not_trigger():
    # An alarm sheet links both parts; it is about neither.
    listing = passage(1, "ALL 4030\nSostituto: PD-17041\n[[CMP - PD-17040]]")
    assert RULES.replacements("PD-17040 obsoleto?", [listing]) == {}


def test_more_of_what_the_first_search_has_is_not_added():
    # The replacement's sheet is already there (its obsolescence note): its
    # other sections are not added; the stock row, from another document, is.
    sheet_note = passage(5, "CMP - PD-17041\nObsolescenza: sostituisce il PD-17040", document=50)
    sheet_more = passage(6, "CMP - PD-17041\nDescrizione: relè regolabile", document=50)
    search = FakeSearch([sheet_note, sheet_more, STOCK_NEW])
    result = RULES.extend(search, "PD-17040 obsoleto: quanti in sede?", [OBSOLETE, sheet_note], 2)
    assert [p.chunk_id for p in result] == [1, 5, 2]


def test_a_row_of_the_same_table_about_the_replacement_is_added():
    # ERP-001: the old part's row gives the replacement, the new part's row its lead time.
    old_row = passage(7, "ERP-001\nCodice: PD-12099 · Sostituito da: PD-12030", document=70)
    new_row = passage(8, "ERP-001\nCodice: PD-12030 · Lead time: 25", document=70)
    result = RULES.extend(FakeSearch([new_row]), "PD-12099 fuori produzione?", [old_row], 2)
    assert [p.chunk_id for p in result] == [7, 8]


def test_only_the_first_candidates_of_the_second_search_are_looked_at():
    far = [passage(20 + i, f"nota {i}") for i in range(10)] + [STOCK_NEW]
    assert RULES.extend(FakeSearch(far), "PD-17040?", [OBSOLETE], 2) == [OBSOLETE]


def test_no_replacement_no_second_search():
    search = FakeSearch([STOCK_NEW])
    assert RULES.extend(search, "Quanti PD-12030?", [OTHER], 1) == [OTHER]
    assert search.queries == []


def test_zero_passages_turns_it_off():
    search = FakeSearch([STOCK_NEW])
    assert ReplacementSearch(max_passages=0).extend(search, "PD-17040?", [OBSOLETE], 1) == [
        OBSOLETE
    ]
    assert search.queries == []


def add(conn, name, text, levels):
    chunks = [Chunk(f"{name}\n{text}", "Riga", None, None, 10)]
    save_version(
        conn,
        DocumentVersion("filesystem", f"/docs/{name}.md", name, name, list(levels)),
        chunks,
        EMBEDDER.embed_documents([c.content for c in chunks]),
        EMBEDDER.model_name,
    )


def test_second_search_keeps_the_access_level(conn):
    add(conn, "obsolescenze", "relè PD-17040 obsoleto Sostituto: PD-17041", (1, 2))
    add(conn, "scorte", "relè PD-17041 giacenza sede 4", (2,))
    retriever = Retriever(conn, EMBEDDER, top_k=5, method="hybrid")
    question = "relè PD-17040 obsoleto giacenza"

    def found(level):
        first = retriever.search(question, level)
        assert [p.title for p in first][:1] == ["obsolescenze"]
        return [p.title for p in RULES.extend(retriever.search, question, first[:1], level)]

    assert found(2) == ["obsolescenze", "scorte"]
    assert found(1) == ["obsolescenze"]  # stock is not readable at level 1

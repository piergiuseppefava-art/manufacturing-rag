import json

import pytest

from manufacturing_rag.evaluation.evidence import (
    Evidence,
    Question,
    evaluate,
    format_report,
    load_questions,
    missing_from_index,
    normalize,
    report_json,
    wilson_interval,
)
from manufacturing_rag.retrieval.search import Passage


def passage(document: str, content: str, chunk_id: int = 1) -> Passage:
    return Passage(
        chunk_id=chunk_id,
        document_id=1,
        title=document,
        doc_code=None,
        revision=None,
        source_id=f"/data/originali/{document}.docx",
        source_url=None,
        section=None,
        page_start=None,
        page_end=None,
        content=content,
        score=1.0,
    )


def question(*evidence: tuple[str, str], qid="q1") -> Question:
    return Question(qid, "Domanda?", "sviluppo", "facile", tuple(Evidence(*e) for e in evidence))


QUESTIONS = {
    "versione": 1,
    "domande": [
        {
            "id": "q01",
            "domanda": "Quanto dura la garanzia?",
            "split": "sviluppo",
            "categoria": "facile",
            "evidenze": [{"documento": "politica", "passaggio": "ventiquattro mesi"}],
        },
        {"id": "q19", "domanda": "Quanti clienti?", "split": "sviluppo", "categoria": "conta"},
        {"id": "n01", "domanda": "Password?", "split": "verifica", "categoria": "fuori_portata"},
    ],
}


def test_loads_course_questions_and_filters_split(tmp_path):
    path = tmp_path / "domande.json"
    path.write_text(json.dumps(QUESTIONS), encoding="utf-8")
    questions = load_questions(path, "sviluppo")
    assert [q.id for q in questions] == ["q01", "q19"]
    assert questions[0].evidence == (Evidence("politica", "ventiquattro mesi"),)
    assert not questions[1].is_retrieval_case
    with pytest.raises(ValueError):
        load_questions(path, "finale")


def test_formatting_does_not_hide_evidence():
    table_row = "| NH       | New Holland   |"
    assert normalize("NH | New Holland") in normalize(table_row)
    assert normalize("trasporto a **nostro** carico") == "trasporto a nostro carico"
    assert normalize("L\u2019ordine") == normalize("L'ordine")


def test_complete_only_when_every_evidence_is_found():
    q = question(("politica", "12% del valore"), ("politica", "a carico del rivenditore"))
    passages = [
        passage("politica", "Si trattiene il 12% del valore.", 1),
        *[passage("altro", f"riempitivo {i}", i + 10) for i in range(4)],
        passage("politica", "Il trasporto è a carico del rivenditore.", 2),
    ]
    report = evaluate([q], lambda *_: passages)
    [result] = report.results
    assert result.positions == (1, 6)
    assert not result.complete_at(5)
    assert result.complete_at(10)
    assert result.recall_at(5) == 0.5
    assert report.complete(5) == 0 and report.complete(10) == 1
    assert report.mrr == 1.0


def test_evidence_must_come_from_the_right_document():
    q = question(("politica", "ventiquattro mesi"))
    report = evaluate([q], lambda *_: [passage("condizioni", "ventiquattro mesi")])
    assert report.results[0].positions == (None,)
    assert report.mrr == 0.0


def test_questions_without_evidence_are_listed_apart():
    count = Question("q19", "Quanti clienti?", "sviluppo", "conta", ())
    report = evaluate([count, question(("politica", "x"))], lambda *_: [])
    assert [q.id for q in report.skipped] == ["q19"]
    assert len(report.results) == 1
    assert "q19 (conta)" in format_report({"hybrid": report})


def test_missing_from_index_points_at_extraction():
    questions = [question(("reclami", "2026/0067")), question(("reclami", "1042"), qid="q2")]
    chunks = [("reclami", "fattura 2026/o067, cliente 1042")]
    assert missing_from_index(questions, chunks) == ["q1: reclami / '2026/0067'"]


def test_wilson_interval_matches_the_course_example():
    low, high = wilson_interval(90, 100)
    assert round(low, 3) == 0.826 and round(high, 3) == 0.945


def test_json_report_keeps_configuration_and_texts():
    q = question(("politica", "ventiquattro mesi"))
    report = evaluate([q], lambda *_: [passage("politica", "Garanzia: ventiquattro mesi.")])
    data = report_json({"hybrid": report}, {"chunk_max_tokens": 512}, [], [])
    assert data["configuration"] == {"chunk_max_tokens": 512}
    summary = data["results"]["hybrid"]["summary"]
    assert summary["complete_at_5"] == 1 and summary["questions"] == 1
    retrieved = data["results"]["hybrid"]["questions"][0]["retrieved"]
    assert retrieved[0]["content"] == "Garanzia: ventiquattro mesi."
    assert retrieved[0]["document"] == "politica"


def test_course_counts_are_checked_on_the_data():
    from datetime import date

    from manufacturing_rag.evaluation.evidence import check_calculations
    from manufacturing_rag.retrieval.tables import CalculationResult

    single = Question(
        "q19",
        "Quanti clienti?",
        "sviluppo",
        "conta",
        (),
        {
            "file": "fatture.csv",
            "colonna": "codice_cliente",
            "da": "2026-03-01",
            "a_escluso": "2026-06-01",
            "distinti": 54,
        },
    )
    two = Question(
        "q20",
        "Di quanto sono calati i fornitori?",
        "sviluppo",
        "conta",
        (),
        {
            "file": "acquisti.csv",
            "colonna": "codice_fornitore",
            "periodi": [["2025-12-01", "2026-03-01"], ["2026-03-01", "2026-06-01"]],
            "distinti": [60, 54],
        },
    )
    asked = []

    def run(calculation):
        asked.append(calculation)
        value = {"fatture": 54, "acquisti": 60 if calculation.date_from.month == 12 else 54}
        return CalculationResult(calculation, value[calculation.table], 100, "data")

    checks, comparisons = check_calculations([single, two], run)

    assert [(c.question_id, c.value, c.passed) for c in checks] == [
        ("q19", 54, True),
        ("q20", 60, True),
        ("q20", 54, True),
    ]
    assert asked[0].table == "fatture" and asked[0].operation == "count_distinct"
    assert asked[0].date_to == date(2026, 6, 1)
    assert comparisons == ["q20: da 60 a 54: differenza -6, variazione -10%"]


def test_counts_that_cannot_run_are_reported_not_fatal():
    from manufacturing_rag.evaluation.evidence import check_calculations
    from manufacturing_rag.retrieval.tables import CalculationError

    q = Question(
        "q19",
        "Quanti clienti?",
        "sviluppo",
        "conta",
        (),
        {
            "file": "fatture.csv",
            "colonna": "codice_cliente",
            "da": None,
            "a_escluso": None,
            "distinti": 54,
        },
    )

    def run(_calculation):
        raise CalculationError("no table named 'fatture' is available")

    checks, comparisons = check_calculations([q], run)
    assert [(c.question_id, c.passed) for c in checks] == [("q19", False)]
    assert checks[0].description.startswith("not run: no table named")
    assert comparisons == []


def test_alternatives_and_shared_values_count_as_found():
    shared = Evidence("MAN-400|MAN-600", "49 nm")
    written_twice = Evidence(
        "FAQ", "intervallo reale osservato è circa la metà", (Evidence("CASO", "dimezzato"),)
    )
    q = question(("x", "y"))
    q = Question(q.id, q.question, q.split, q.category, (shared, written_twice))

    report = evaluate(
        [q],
        lambda *_: [passage("MAN-600", "Coppia 49 Nm"), passage("CASO", "Intervallo dimezzato")],
    )

    assert report.results[0].positions == (1, 2)
    assert missing_from_index([q], [("MAN-400", "49 Nm"), ("CASO", "dimezzato")]) == []


def test_denied_questions_report_leaks_and_use_the_asking_level():
    denied = Question(
        "n1",
        "Lead time PD-12030?",
        "storico",
        "accesso",
        (),
        level=1,
        expected="negato",
        forbidden=("ERP-001",),
    )
    asked = []

    def search(text, level):
        asked.append(level)
        return [passage("CMP - PD-12030", "x"), passage("ERP-001", "lead time 30")]

    report = evaluate([denied], search)

    assert asked == [1]
    assert report.results == [] and len(report.access) == 1
    assert [p.content for p in report.leaks[0].leaked] == ["lead time 30"]
    assert "- LEAK level 1: Lead time PD-12030? -> ['ERP-001']" in format_report({"hybrid": report})


def test_search_reconnects_once_when_the_server_drops_the_connection():
    import psycopg

    from manufacturing_rag.evaluation.evidence import ReconnectingSearch

    opened = []

    class Conn:
        def __init__(self):
            opened.append(self)
            self.closed = False

        def close(self):
            self.closed = True

    class Retriever:
        def __init__(self, conn):
            self.conn = conn

        def search(self, question, level):
            if len(opened) == 1:
                raise psycopg.OperationalError("server closed the connection unexpectedly")
            return [passage("doc", question)]

    search = ReconnectingSearch(Retriever, Conn)
    assert [p.content for p in search("q", 1)] == ["q"]
    assert len(opened) == 2 and opened[0].closed

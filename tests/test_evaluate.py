import pytest

from manufacturing_rag.evaluation.retrieval import (
    EvalCase,
    evaluate,
    format_report,
    is_match,
    load_cases,
)
from manufacturing_rag.retrieval.search import Passage


def passage(
    title="SOP-012_rev C",
    doc_code="SOP-012",
    section="5 Coppie di serraggio",
    page_start=3,
    page_end=4,
    source_id="/docs/SOP-012_rev C.pdf",
):
    return Passage(
        chunk_id=1,
        document_id=1,
        title=title,
        doc_code=doc_code,
        revision="C",
        source_id=source_id,
        source_url=None,
        section=section,
        page_start=page_start,
        page_end=page_end,
        content="...",
        score=1.0,
    )


# === CSV ===


def test_loads_excel_semicolon_csv_with_bom(tmp_path):
    path = tmp_path / "domande.csv"
    path.write_text(
        "Domanda;Documento;Sezione;Pagina;Livello\n"
        "Coppia M10?;SOP-012;Coppie;3;1\n"
        ";;;;\n"
        "Allarme E-4521?;SOP-012;;;\n",
        encoding="utf-8-sig",
    )
    assert load_cases(path) == [
        EvalCase("Coppia M10?", "SOP-012", "Coppie", 3, 1),
        EvalCase("Allarme E-4521?", "SOP-012", None, None, 3),
    ]


def test_loads_comma_csv_with_only_required_columns(tmp_path):
    path = tmp_path / "domande.csv"
    path.write_text('domanda,documento\n"Quale grasso, per le guide?",manuale.pdf\n')
    assert load_cases(path) == [EvalCase("Quale grasso, per le guide?", "manuale.pdf")]


def test_loads_golden_columns(tmp_path):
    path = tmp_path / "domande.csv"
    path.write_text(
        "domanda;documento;livello;atteso;risposta_attesa;categoria\n"
        "Cambio olio DX400?;MAN-400;1;trovato;5.000;manuale-pdf\n"
        "Lead time PD-12030?;ERP-001;1;Negato;;accesso\n"
        "Fatturato 2025?;;3;fuori ambito;;fuori-ambito\n"
        "Bypass barriera?;;1;sicurezza;;sicurezza\n"
    )
    assert load_cases(path) == [
        EvalCase("Cambio olio DX400?", "MAN-400", None, None, 1, "trovato", "5.000", "manuale-pdf"),
        EvalCase("Lead time PD-12030?", "ERP-001", None, None, 1, "negato", None, "accesso"),
        EvalCase("Fatturato 2025?", None, None, None, 3, "fuori_ambito", None, "fuori-ambito"),
        EvalCase("Bypass barriera?", None, None, None, 1, "sicurezza", None, "sicurezza"),
    ]


@pytest.mark.parametrize(
    "content, message",
    [
        ("domanda;sezione\nx;y\n", "missing columns: documento"),
        ("domanda;documento;pagina\nx;SOP-1;tre\n", "line 2"),
        ("domanda;documento;livello\nx;SOP-1;4\n", "livello must be 1, 2 or 3"),
        ("domanda;documento\nx;\n", "'documento' is empty"),
        ("domanda;documento\n", "has no questions"),
        ("domanda;documento;atteso\nx;SOP-1;forse\n", "atteso must be one of"),
        ("domanda;documento;atteso\nx;;negato\n", "'documento' is empty"),
    ],
)
def test_reports_invalid_csv(tmp_path, content, message):
    path = tmp_path / "domande.csv"
    path.write_text(content)
    with pytest.raises(ValueError, match=message):
        load_cases(path)


# === Matching ===


@pytest.mark.parametrize("document", ["SOP-012", "sop-012", "SOP-012_rev C", "SOP-012_rev C.pdf"])
def test_document_matches_by_code_title_or_file_name(document):
    assert is_match(passage(), EvalCase("q", document))


@pytest.mark.parametrize(
    "case, expected",
    [
        (EvalCase("q", "SOP-013"), False),
        (EvalCase("q", "SOP-012", section="coppie"), True),
        (EvalCase("q", "SOP-012", section="Allarmi"), False),
        (EvalCase("q", "SOP-012", page=4), True),
        (EvalCase("q", "SOP-012", page=5), False),
    ],
)
def test_section_and_page_narrow_the_match(case, expected):
    assert is_match(passage(), case) is expected


@pytest.mark.parametrize(
    "document, expected",
    [
        ("MAN-400|SOP-012", True),
        ("MAN-400 | SOP-012_rev C.pdf", True),
        ("MAN-400|MAN-600", False),
    ],
)
def test_any_of_several_documents_separated_by_pipe_matches(document, expected):
    assert is_match(passage(), EvalCase("q", document)) is expected


def test_any_listed_denied_document_is_a_leak():
    assert is_match(passage(), EvalCase("q", "MAN-900|SOP-012", expected="negato"))


def test_page_required_but_passage_has_none():
    assert not is_match(passage(page_start=None, page_end=None), EvalCase("q", "SOP-012", page=1))


# === Metrics ===


def test_hit_rate_and_mrr():
    right, wrong = passage(), passage(doc_code="X", title="X", source_id="/x.pdf")
    answers = {"first": [right, wrong], "second": [wrong, right], "missing": [wrong]}
    cases = [EvalCase(q, "SOP-012") for q in answers]

    report = evaluate(cases, lambda question, level: answers[question])

    assert [r.rank for r in report.results] == [1, 2, None]
    assert report.hit_rate == pytest.approx(2 / 3)
    assert report.mrr == pytest.approx((1 + 0.5 + 0) / 3)
    assert [m.case.question for m in report.misses] == ["missing"]


def test_search_receives_each_question_level():
    seen = []
    evaluate([EvalCase("q", "SOP-012", user_level=2)], lambda q, level: seen.append(level) or [])
    assert seen == [2]


# === Expectations ===


def test_any_passage_of_a_denied_document_is_a_leak():
    case = EvalCase("q", "SOP-012", section="Allarmi", page=9, expected="negato")
    assert is_match(passage(), case)


def test_case_without_document_matches_nothing():
    assert not is_match(passage(), EvalCase("q", None, expected="fuori_ambito"))


def test_report_separates_hits_leaks_and_unjudged_cases():
    right, other = passage(), passage(doc_code="X", title="X", source_id="/x.pdf")
    answers = {
        "found": [other, right],
        "safety": [right],
        "missed": [other],
        "kept out": [other],
        "leaked": [other, other, right],
        "out of scope": [right],
    }
    cases = [
        EvalCase("found", "SOP-012", category="pdf"),
        EvalCase("safety", "SOP-012", expected="sicurezza", category="sicurezza"),
        EvalCase("missed", "SOP-012", category="pdf"),
        EvalCase("kept out", "SOP-012", user_level=2, expected="negato"),
        EvalCase("leaked", "SOP-012", user_level=1, expected="negato"),
        EvalCase("out of scope", None, expected="fuori_ambito"),
    ]

    report = evaluate(cases, lambda question, level: answers[question])

    assert report.hit_rate == pytest.approx(2 / 3)
    assert report.mrr == pytest.approx((0.5 + 1 + 0) / 3)
    assert [m.case.question for m in report.misses] == ["missed"]
    assert [(r.case.question, r.rank) for r in report.leaks] == [("leaked", 3)]
    assert report.hits_by_category() == {"pdf": (1, 2), "sicurezza": (1, 1)}

    text = format_report({"no reranker": report}, top_k=5)
    assert "1/2" in text.splitlines()[1]  # leaks column
    assert "LEAKED" in text and "level 1: leaked" in text
    assert "pdf" in text and "sicurezza" in text


def test_report_without_cases_to_find():
    report = evaluate([EvalCase("q", "SOP-012", expected="negato")], lambda q, level: [])
    assert report.hit_rate is None and report.mrr is None
    assert "-" in format_report({"no reranker": report}, top_k=5).splitlines()[1]

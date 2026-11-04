import pytest

from production_api.retrieval.evaluate import EvalCase, evaluate, is_match, load_cases
from production_api.retrieval.search import Passage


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


@pytest.mark.parametrize(
    "content, message",
    [
        ("domanda;sezione\nx;y\n", "missing columns: documento"),
        ("domanda;documento;pagina\nx;SOP-1;tre\n", "line 2"),
        ("domanda;documento;livello\nx;SOP-1;4\n", "livello must be 1, 2 or 3"),
        ("domanda;documento\nx;\n", "'documento' is empty"),
        ("domanda;documento\n", "has no questions"),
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

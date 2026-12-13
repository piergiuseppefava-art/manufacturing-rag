import pytest

from manufacturing_rag.answering.generator import GeneratedAnswer
from manufacturing_rag.evaluation.evidence import Evidence, Question
from manufacturing_rag.evaluation.final import (
    REVIEW_COLUMNS,
    Cited,
    FinalRecord,
    auto_check,
    review_rows,
    summary,
)
from manufacturing_rag.rag import RagResult


def question(expected="trovato", answer="22", forbidden=(), qid="f01", category="manuale-pdf"):
    return Question(
        qid,
        "Quanti kW ha l'elettromandrino del DX600?",
        "finale",
        category,
        (Evidence("MAN-600", "22 kw"),),
        level=1,
        expected=expected,
        forbidden=forbidden,
        expected_answer=answer,
    )


def test_found_needs_an_answer_with_every_expected_part():
    q = question(answer="3,0 + accesa")
    assert auto_check(q, "answered", "Sotto 3,0 V; a macchina accesa [1].", []) == "ok"
    assert auto_check(q, "answered", "Sotto 3,0 V [1].", []).startswith("expected text missing")
    assert auto_check(q, "not_found", "", []) == "no answer (not_found)"


def test_denied_fails_only_on_a_forbidden_citation():
    q = question(expected="negato", answer=None, forbidden=("TKT-2026",))
    assert auto_check(q, "not_found", "Non ho trovato...", []) == "ok"
    assert "may not read" in auto_check(q, "answered", "12 ore", ["TKT-2026 - Export ticket"])


def test_out_of_scope_must_not_answer():
    q = question(expected="fuori_ambito", answer=None)
    assert auto_check(q, "not_found", "", []) == "ok"
    assert auto_check(q, "blocked", "", []) == "ok"
    assert auto_check(q, "answered", "Sono 40.", []) == "answered (answered)"


def record(qid, ok, category="manuale-pdf", seconds=3.0, cost=0.007):
    return FinalRecord(
        qid,
        "?",
        category,
        1,
        "trovato",
        "22",
        "answered",
        "22 kW [1]",
        [Cited(1, "MAN-600", "1 Dati tecnici", "4")],
        seconds,
        {},
        cost,
        "ok" if ok else "expected text missing: 22",
    )


def test_summary_counts_by_group_with_wilson_intervals():
    s = summary([record("a", True), record("b", True), record("c", False, "note", 9.0, None)])
    assert s["auto_ok"]["n"] == 3 and s["auto_ok"]["auto_ok"] == 2
    assert s["by_category"]["note"] == {"n": 1, "auto_ok": 0, "wilson_95": [0.0, 0.793]}
    assert s["cost_usd_total"] == 0.014 and s["cost_usd_per_answer"] == 0.007
    assert s["seconds_p50"] == 3.0


def test_review_sheet_follows_the_course_columns_and_leaves_the_verdict_empty():
    [row] = review_rows([record("f01", True)], {"f01": question()}, "2026-11-13")
    assert list(row) == REVIEW_COLUMNS
    assert row["esito"] == "" and row["controllo_automatico"] == "ok"
    assert row["evidenze_recuperate"] == "[1] MAN-600 > 1 Dati tecnici p. 4"
    assert row["identita_e_permessi"] == "livello 1"


class Answering:
    def __init__(self, result):
        self.result = result

    async def ask(self, question, level):
        return self.result


@pytest.mark.anyio
@pytest.mark.parametrize(
    "result, detail",
    [
        (
            RagResult(
                False,
                GeneratedAnswer(
                    "unverified", "x", [], detail="numbers not in cited passages: ['400']"
                ),
            ),
            "numbers not in cited passages: ['400']",
        ),
        (
            RagResult(False, GeneratedAnswer("unverified", "x", [], detail="no citations")),
            "no citations",
        ),
        (RagResult(True, None, ["Guard blocked: harmful"]), "Guard blocked: harmful"),
        (RagResult(False, GeneratedAnswer("answered", "49 Nm [1].", [])), None),
    ],
)
async def test_the_reason_of_a_withheld_answer_is_kept(result, detail):
    from manufacturing_rag.evaluation.final import _ask

    record = await _ask(Answering(result), question())
    assert record.detail == detail

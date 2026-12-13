"""The comparison of number checks for development runs
(evaluation/number_check.py)."""

from dataclasses import replace
from datetime import date

from manufacturing_rag.answering import generator
from manufacturing_rag.answering.verification import unsupported_numbers
from manufacturing_rag.evaluation.number_check import Comparison, check_at
from tests.test_generator import TORQUES

TODAY = date(2026, 12, 13)
STOCK = replace(TORQUES, chunk_id=3, content="Codice: PD-12030 · Giacenza Sede: 4")


def any_unit(answer, sources, context=()):
    """The 204d091 check, near enough: a value with a unit in any form."""
    return unsupported_numbers(answer.replace("bar", "Nm"), sources, context)


def compare(answer, passages):
    comparison = Comparison(generator._unsupported, any_unit)
    return comparison, comparison(answer, {1}, passages, "domanda?", TODAY)


def test_the_check_in_use_decides_and_divergences_are_recorded():
    comparison, result = compare("Pressione 49 bar [1].", [TORQUES])
    assert result == ["49"]  # the check in use: Nm in the header, bar in the answer
    [divergence] = comparison.divergences
    assert divergence["previous_check_unsupported"] == []
    assert divergence["old_check_unsupported"] == []
    assert divergence["cited"][0]["content"] == TORQUES.content
    assert comparison.only_by_exception == []


def test_answers_passing_only_by_the_exception_are_listed_with_their_passage():
    comparison, result = compare("Ci sono 4 pezzi [1].", [STOCK])
    assert result == []
    [entry] = comparison.only_by_exception
    assert entry["backed_only_by_the_bare_number"] == ["4"]
    assert entry["cited"][0]["content"] == STOCK.content
    assert comparison.report("204d091")["answers_checked"] == 1


def test_agreement_records_nothing():
    comparison, result = compare("Serrare a 49 Nm [1].", [TORQUES])
    assert result == []
    assert comparison.divergences == comparison.only_by_exception == []


def test_the_check_of_a_revision_is_loaded_from_git():
    check = check_at("HEAD")
    assert check("Serrare a 45 Nm [1].", ["Coppia: 49 Nm"]) == ["45"]

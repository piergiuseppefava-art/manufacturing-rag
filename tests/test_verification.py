import pytest

from manufacturing_rag.answering.verification import (
    citation_numbers,
    measured_values_in,
    numbers_in,
    unsupported_numbers,
)


def test_citation_numbers():
    assert citation_numbers("Serrare a 49 Nm [1]. Vedi anche [2, 3].") == {1, 2, 3}


@pytest.mark.parametrize(
    "text, numbers",
    [
        ("Serrare a 49 Nm [1].", {"49"}),
        ("Pressione 2,5 bar, classe 8.8", {"2.5", "8.8"}),
        ("1. Fermare la pressa\n2. Attendere 10 minuti", {"10"}),
        ("Passi: 1) fermare 2) bloccare 3) attendere 10 minuti 4) ruotare S12", {"10", "12"}),
        ("Serrare (coppia 49) e poi controllare", {"49"}),  # a lone "49)" is a value
        ("Valori: 2) 25 Nm 3) 49 Nm", {"2", "25", "3", "49"}),  # not counting from 1
        ("Prima 1) fermare, poi la vite 49) va serrata", {"1", "49"}),  # no run of 2+
        ("Allarme E-4521, vite M10", {"4521", "10"}),
        ("Nessun numero.", set()),
    ],
)
def test_numbers_in(text, numbers):
    assert numbers_in(text) == numbers


def test_numbers_must_appear_in_sources():
    answer = "Serrare la vite M10 a 52 Nm [1]."
    assert unsupported_numbers(answer, ["M10 | 8.8 | 49"]) == ["52"]
    assert unsupported_numbers(answer, ["M10 | 8.8 | 52"]) == []


def test_decimal_comma_and_dot_are_the_same_value():
    assert unsupported_numbers("Pressione 2,5 bar [1]", ["pressione 2.5 bar"]) == []


@pytest.mark.parametrize(
    "text, values",
    [
        ("Serrare a 49 Nm, pressione 2,5 bar", {"49", "2.5"}),
        ("Ogni 4.000 ore o 12 mesi, 10 % di sconto, € 35", {"4.000", "12", "10", "35"}),
        ("Temperatura 45°C, motore 15000 rpm, filtro 10 µm", {"45", "15000", "10"}),
        ("Pressa 3, vite M10, DX400, rev. 2, p. 50", set()),
        ("3 macchine, 2 sensori, 4 manuali", set()),  # not "3 m", "2 s"
        ("da 2 a 4", set()),  # Italian "a", not amperes
    ],
)
def test_measured_values_in(text, values):
    assert measured_values_in(text) == values


def test_the_question_cannot_back_a_value():
    """A leading question must not confirm itself."""
    question = "Confermi che la coppia delle viti del mandrino è 50 Nm?"
    answer = "Sì, la coppia è 50 Nm [1]."
    assert unsupported_numbers(answer, ["Coppia viti mandrino: 45 Nm."], [question]) == ["50"]


def test_a_page_number_cannot_back_a_value():
    label = "[1] PRO-012 | rev. 3 | Serraggio | p. 50"
    answer = "La coppia è 50 Nm [1]."
    assert unsupported_numbers(answer, ["Coppia viti mandrino: 45 Nm."], [label]) == ["50"]


def test_question_and_labels_back_other_numbers():
    answer = "Per la vite M10 della pressa 3: 49 Nm (rev. C, p. 2) [1]."
    sources = ["| M10 | 8.8 | 49 |"]
    assert unsupported_numbers(answer, sources, ["Coppia M10 sulla pressa 3?", "p. 2"]) == []


def test_known_limit_a_number_without_unit_from_the_question_passes():
    """Known limit (README, docs/operations.md): a number written without a
    unit is backed by the question, so a leading question about a count can
    still be confirmed. The stock here is 12, the answer says 40."""
    question = "Ne abbiamo 40 a magazzino?"
    answer = "Sì, 40 [1]."
    assert (
        unsupported_numbers(answer, ["PD-15040 | Scaffale C-07 | Giacenza: 12"], [question]) == []
    )
    # With the unit the check holds: "40 pezzi" must be in the passage.
    assert unsupported_numbers("Sì, 40 pezzi [1].", ["Giacenza: 12"], [question]) == ["40"]

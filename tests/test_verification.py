import pytest

from manufacturing_rag.answering.verification import (
    citation_numbers,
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

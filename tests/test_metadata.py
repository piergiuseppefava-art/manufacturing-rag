import argparse

import pytest

from manufacturing_rag.config import get_settings
from manufacturing_rag.ingestion.metadata import detect_language, match_group
from manufacturing_rag.ingestion.pipeline import parse_levels

settings = get_settings()


@pytest.mark.parametrize(
    "stem, code, revision",
    [
        ("SOP-012_rev C", "SOP-012", "C"),
        ("IO-045 Rev.03 cambio stampo", "IO-045", "03"),
        ("MAN-1234_revisione_b", "MAN-1234", "B"),
        ("Manuale pressa 3", None, None),
        ("review meeting notes", None, None),
        ("Allarme E-4521", None, None),
        # A type prefix before the code
        ("CMP - PD-10062 - Pattino guida lineare asse Y equivalente", "PD-10062", None),
        # A code mentioned in the title is not the document's own code
        ("FAQ - Posso montare il pattino equivalente PD-10062 al posto del PD-10061", None, None),
        ("Manuale pressa SOP-012", None, None),
        # Date-style revisions
        ("FONTE - Distinta - Ricambi DX400-DX600 Export ERP - Rev2026-01", None, "2026-01"),
        ("SOP-012 rev.2025-11", "SOP-012", "2025-11"),
    ],
)
def test_code_and_revision_from_file_name(stem, code, revision):
    assert match_group(settings.doc_code_pattern, stem) == code
    assert match_group(settings.revision_pattern, stem) == revision


def test_detects_italian():
    text = (
        "Lubrificare le guide della pressa con il grasso indicato nella tabella per non danneggiare"
    )
    assert detect_language(text) == "it"


def test_detects_english():
    text = "Lubricate the guides of the press with the grease listed in the table for this machine"
    assert detect_language(text) == "en"


def test_too_little_text_has_no_language():
    assert detect_language("M8 25 Nm") is None


@pytest.mark.parametrize(
    "value, levels",
    [("1", [1]), ("2", [2]), ("1,2", [1, 2]), ("2, 1", [1, 2]), ("3", [])],
)
def test_parse_levels(value, levels):
    assert parse_levels(value) == levels


@pytest.mark.parametrize("value", ["", "0", "4", "1,3", "a"])
def test_parse_levels_rejects_invalid(value):
    with pytest.raises(argparse.ArgumentTypeError):
        parse_levels(value)


@pytest.mark.parametrize(
    "question, language",
    [
        ("What does alarm E-4521 mean?", "en"),
        ("How often should the guides be greased?", "en"),
        ("Cosa significa l'allarme E-4521?", "it"),
        ("Quale grasso devo usare?", "it"),
        ("E-4521", None),
        ("pd12011 lead time?", None),
        ("Quanto pesa un DX400?", "it"),
        ("Quanti PD-15070 abbiamo in sede?", "it"),
    ],
)
def test_detects_language_of_short_questions(question, language):
    assert detect_language(question, min_hits=1) == language

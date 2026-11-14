"""Consecutive short sections joined into one chunk (ingestion/parsing.py)."""

from manufacturing_rag.ingestion.parsing import DocumentParser, _Part, merge_sections
from tests.fakes import WordTokenizer

CASE = """# CASO - 2024 - Elettrovalvola bloccata

## Sintomo riportato
Cambio utensile bloccato con allarme 3522 dopo lavori sull'impianto aria.

## Diagnosi
Otturatore bloccato da un residuo solido.

## Soluzione applicata
Pulizia dell'otturatore e sostituzione del filtro aria compressa.

## Attenzione / sicurezza
Scaricare la pressione prima di smontare.
"""


def parse(tmp_path, merge, max_tokens=30):
    path = tmp_path / "CASO - 2024 - Elettrovalvola bloccata.md"
    path.write_text(CASE)
    return DocumentParser(WordTokenizer(max_tokens=max_tokens), merge=merge).parse(path)


def test_off_keeps_one_chunk_per_section(tmp_path):
    chunks = parse(tmp_path, merge=False, max_tokens=200).chunks
    assert [c.section.split(" > ")[-1] for c in chunks] == [
        "Sintomo riportato",
        "Diagnosi",
        "Soluzione applicata",
        "Attenzione / sicurezza",
    ]


def test_symptom_and_solution_end_up_in_one_chunk(tmp_path):
    (chunk,) = parse(tmp_path, merge=True, max_tokens=200).chunks
    assert "allarme 3522" in chunk.content
    assert "sostituzione del filtro aria compressa" in chunk.content
    # The document title once, each section heading before its text.
    assert (
        chunk.content.count("CASO - 2024 - Elettrovalvola bloccata\n") == 2
    )  # file name + heading
    assert "Soluzione applicata\nPulizia dell'otturatore" in chunk.content


def test_merged_section_names_every_section(tmp_path):
    (chunk,) = parse(tmp_path, merge=True, max_tokens=200).chunks
    assert chunk.section == (
        "CASO - 2024 - Elettrovalvola bloccata > "
        "Sintomo riportato | Diagnosi | Soluzione applicata | Attenzione / sicurezza"
    )
    # The safety rules look for "sicurezza" in section titles.
    assert "sicurezza" in chunk.section


def part(*headings, text="testo"):
    return _Part(headings, text, (), "\n".join([*headings, text]))


def test_chapters_without_a_common_heading_stay_apart():
    # A manual: "2. Sicurezza" joined to its neighbours was found less often.
    chapters = [part("1. Dati tecnici"), part("2. Sicurezza"), part("3. Lubrificanti")]
    assert merge_sections(chapters, lambda text: True) == chapters


def test_sections_under_one_heading_are_joined_and_the_next_document_part_is_not():
    parts = [
        part("Manuale", "4.1 Filtri"),
        part("Manuale", "4.2 Cinghie"),
        part("Appendice"),
    ]
    merged = merge_sections(parts, lambda text: True)
    assert [m.headings for m in merged] == [
        ("Manuale", "4.1 Filtri | 4.2 Cinghie"),
        ("Appendice",),
    ]


def test_chunks_stay_within_the_size(tmp_path):
    chunks = parse(tmp_path, merge=True, max_tokens=45).chunks
    assert len(chunks) > 1
    # docling's own chunks do not count the file-name header; merged ones do.
    merged = [c for c in chunks if " | " in c.section]
    assert merged and all(c.token_count <= 45 for c in merged)
    text = "\n".join(c.content for c in chunks)
    for words in ("allarme 3522", "residuo solido", "filtro aria compressa", "Scaricare"):
        assert words in text

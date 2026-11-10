import pytest
from openpyxl import Workbook
from openpyxl.styles import Font

from manufacturing_rag.ingestion.parsing import DocumentParser
from manufacturing_rag.ingestion.pipeline import Ingestor
from manufacturing_rag.ingestion.spreadsheet import read_workbook
from tests.fakes import FakeEmbedder, WordTokenizer


@pytest.fixture
def book(tmp_path):
    """A workbook to fill; save() writes it and returns (texts, warnings)."""
    workbook = Workbook()
    path = tmp_path / "Utensili reparto.xlsx"

    def save():
        workbook.save(path)
        blocks, warnings = read_workbook(path)
        return [block.text for block in blocks], warnings

    workbook.file = path
    workbook.read = save
    return workbook


def fill(sheet, rows, first_row=1):
    for r, row in enumerate(rows, start=first_row):
        for c, value in enumerate(row, start=1):
            if value is not None:
                sheet.cell(r, c, value)


# === Rows ===


def test_each_row_is_a_text_with_its_column_names(book):
    book.active.title = "Frese"
    fill(
        book.active,
        [["Utensile", "Diametro (mm)", "Armadio"], ["FR-204", 12, "A3"], ["FR-310", 20, "B1"]],
    )

    texts, warnings = book.read()

    assert texts == [
        "Foglio: Frese, riga 2\nUtensile: FR-204 · Diametro (mm): 12 · Armadio: A3",
        "Foglio: Frese, riga 3\nUtensile: FR-310 · Diametro (mm): 20 · Armadio: B1",
    ]
    assert warnings == []


def test_rows_above_the_header_are_kept_as_notes(book):
    fill(
        book.active,
        [
            ["ELENCO UTENSILI"],
            ["rivisto da G. a marzo"],
            [],
            ["Utensile", "Armadio"],
            ["FR-204", "A3"],
        ],
    )

    texts, _ = book.read()

    assert texts[0].endswith("Utensile: FR-204 · Armadio: A3")
    assert "A1: ELENCO UTENSILI\nA2: rivisto da G. a marzo" in texts[1]


def test_two_row_header_with_merged_cells_is_joined(book):
    sheet = book.active
    fill(
        sheet,
        [
            ["Utensile", "Durata", None, "Armadio"],
            [None, "Acciaio", "Alluminio", None],
            ["FR-204", 90, 240, "A3"],
        ],
    )
    sheet.merge_cells("B1:C1")
    sheet.merge_cells("A1:A2")
    sheet.merge_cells("D1:D2")

    texts, _ = book.read()

    assert texts == [
        "Foglio: Sheet, riga 3\n"
        "Utensile: FR-204 · Durata Acciaio: 90 · Durata Alluminio: 240 · Armadio: A3"
    ]


def test_merged_title_is_not_taken_for_a_header(book):
    sheet = book.active
    fill(sheet, [["ELENCO UTENSILI"], ["Utensile", "Armadio"], ["FR-204", "A3"]])
    sheet.merge_cells("A1:D1")

    texts, _ = book.read()

    assert texts[0].endswith("Utensile: FR-204 · Armadio: A3")


def test_header_is_kept_after_blank_rows_and_group_labels(book):
    fill(
        book.active,
        [
            ["Utensile", "Tipo", "Armadio"],
            ["FR-204", "fresa", "A3"],
            [],
            ["PUNTE"],
            ["PN-020", "punta", "C2"],
        ],
    )

    texts, _ = book.read()

    assert texts[1] == "Foglio: Sheet, riga 5\nUtensile: PN-020 · Tipo: punta · Armadio: C2"
    assert "A4: PUNTE" in texts[2]


def test_second_table_in_the_same_sheet_gets_its_own_header(book):
    fill(
        book.active,
        [
            ["Utensile", "Tipo", "Armadio"],
            ["FR-204", "fresa", "A3"],
            [],
            ["Responsabili armadi"],
            ["Armadio", "Responsabile"],
            ["A3", "Bianchi"],
        ],
    )

    texts, _ = book.read()

    assert "Foglio: Sheet, riga 6\nArmadio: A3 · Responsabile: Bianchi" in texts


def test_bold_row_after_a_blank_row_starts_a_new_table(book):
    sheet = book.active
    fill(
        sheet,
        [
            ["Utensile", "Tipo", "Armadio"],
            ["FR-204", "fresa", "A3"],
            [],
            ["Armadio", "Responsabile"],
            ["A3", "Bianchi"],
        ],
    )
    for cell in sheet[4]:
        cell.font = Font(bold=True)

    texts, _ = book.read()

    assert "Foglio: Sheet, riga 5\nArmadio: A3 · Responsabile: Bianchi" in texts


def test_cell_merged_downwards_is_repeated_on_each_row(book):
    sheet = book.active
    fill(sheet, [["Reparto", "Utensile", "Pezzi"], ["Tornitura", "UT-01", 4], [None, "UT-02", 7]])
    sheet.merge_cells("A2:A3")

    texts, _ = book.read()

    assert texts[1] == "Foglio: Sheet, riga 3\nReparto: Tornitura · Utensile: UT-02 · Pezzi: 7"


def test_cell_outside_the_table_is_kept_as_a_note(book):
    sheet = book.active
    fill(sheet, [["Utensile", "Armadio"], ["FR-204", "A3"]])
    sheet["F2"] = "non prestare a esterni"

    texts, _ = book.read()

    assert texts[0] == "Foglio: Sheet, riga 2\nUtensile: FR-204 · Armadio: A3"
    assert texts[1] == "Foglio: Sheet, note fuori tabella\nF2: non prestare a esterni"


def test_sheet_without_a_header_keeps_its_rows_and_warns(book):
    fill(book.active, [["FR-204", 12, "A3"], ["FR-310", 20, "B1"]])

    texts, warnings = book.read()

    assert texts == [
        "Foglio: Sheet, riga 1\nFR-204 | 12 | A3",
        "Foglio: Sheet, riga 2\nFR-310 | 20 | B1",
    ]
    assert len(warnings) == 1
    assert warnings[0].startswith('2 row(s) in sheet "Sheet" have no recognisable header')


def test_dates_and_whole_numbers_are_written_plainly(book):
    from datetime import datetime

    fill(book.active, [["Utensile", "Acquisto", "Prezzo"], ["FR-204", datetime(2025, 3, 7), 48.0]])

    texts, _ = book.read()

    assert texts[0].endswith("Utensile: FR-204 · Acquisto: 07/03/2025 · Prezzo: 48")


# === Hidden content ===


def test_hidden_sheet_column_and_row_are_not_indexed(book):
    sheet = book.active
    sheet.title = "Frese"
    fill(sheet, [["Utensile", "Armadio", "Costo"], ["FR-204", "A3", 310], ["FR-999", "Z9", 5]])
    sheet.column_dimensions["C"].hidden = True
    sheet.row_dimensions[3].hidden = True
    secret = book.create_sheet("Fornitori riservati")
    fill(secret, [["Fornitore", "Sconto"], ["Rossi", 30]])
    secret.sheet_state = "hidden"

    texts, warnings = book.read()

    assert texts == ["Foglio: Frese, riga 2\nUtensile: FR-204 · Armadio: A3"]
    assert warnings == [
        'hidden column(s) C in sheet "Frese" not indexed',
        '1 hidden row(s) in sheet "Frese" not indexed',
        'hidden sheet "Fornitori riservati" not indexed',
    ]


def test_formula_without_a_saved_result_is_reported(book):
    fill(book.active, [["Utensile", "Pezzi"], ["FR-204", 4], ["Totale pezzi", "=SUM(B2:B2)"]])

    _, warnings = book.read()

    assert warnings == [
        '1 formula(s) in sheet "Sheet" have no saved result: open and save the file in Excel'
    ]


# === Nothing visible is lost ===


def test_every_visible_value_reaches_a_block(book):
    sheet = book.active
    rows = [
        ["REGISTRO PRESTITI"],
        [],
        ["Utensile", "Prestito", None, "Stato"],
        [None, "A chi", "Dal", None],
        ["FR-204", "Verdi", "3/2", "fuori"],
        [],
        ["FR-310", "Neri", "10-feb", "rientrato"],
        [None, "Totale", 2],
        [],
        ["da ricontrollare a fine mese"],
    ]
    fill(sheet, rows)
    sheet.merge_cells("B3:C3")
    sheet["H5"] = "manca la custodia"

    texts, _ = book.read()

    everything = "\n".join(texts)
    for row in rows:
        for value in row:
            if value is not None:
                assert str(value) in everything


# === Through the pipeline ===


def test_excel_file_is_indexed_row_by_row_with_warnings(conn, book):
    from manufacturing_rag.config import get_settings

    sheet = book.active
    sheet.title = "Frese"
    fill(sheet, [["Utensile", "Armadio", "Costo"], ["FR-204", "A3", 310], ["FR-310", "B1", 420]])
    sheet.column_dimensions["C"].hidden = True
    book.save(book.file)
    settings = get_settings()
    ingestor = Ingestor(
        conn,
        DocumentParser(WordTokenizer()),
        FakeEmbedder(),
        settings.doc_code_pattern,
        settings.revision_pattern,
    )

    (result,) = ingestor.ingest(book.file, [1])

    assert (result.status, result.detail) == ("added", "2 chunks")
    assert result.warning == 'hidden column(s) C in sheet "Frese" not indexed'
    rows = conn.execute("select content, section from chunks order by chunk_index").fetchall()
    assert rows[0] == (
        "Utensili reparto\nFoglio: Frese, riga 2\nUtensile: FR-204 · Armadio: A3",
        "Frese",
    )
    assert not any("310" in content and "Costo" in content for content, _ in rows)


def test_force_reads_an_unchanged_file_again(conn, book):
    from manufacturing_rag.config import get_settings

    fill(book.active, [["Utensile", "Armadio"], ["FR-204", "A3"]])
    book.save(book.file)
    settings = get_settings()
    ingestor = Ingestor(
        conn,
        DocumentParser(WordTokenizer()),
        FakeEmbedder(),
        settings.doc_code_pattern,
        settings.revision_pattern,
    )
    ingestor.ingest(book.file, [1])

    assert ingestor.ingest(book.file, [1])[0].status == "unchanged"
    assert ingestor.ingest(book.file, [1], force=True)[0].status == "updated"
    assert conn.execute("select count(*) from documents").fetchone() == (1,)

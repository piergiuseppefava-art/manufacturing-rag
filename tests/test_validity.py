import re
from datetime import date

import pytest

from manufacturing_rag.ingestion.validity import (
    Period,
    ValidityError,
    read_all,
    read_validity,
)


def write(folder, text):
    (folder / "_validita.csv").write_text(text, encoding="utf-8")


def test_reads_periods_with_semicolons_italian_dates_and_notes(tmp_path):
    write(
        tmp_path,
        "file;valido_dal;valido_fino_al_escluso;note\n"
        "condizioni.docx;2026-01-01;;sostituisce l'edizione 2024\n"
        "contratto.pdf;01/03/2026;01/03/2027;12 mesi\n"
        "\n",
    )
    assert read_validity(tmp_path) == {
        (tmp_path / "condizioni.docx").resolve(): Period(date(2026, 1, 1), None),
        (tmp_path / "contratto.pdf").resolve(): Period(date(2026, 3, 1), date(2027, 3, 1)),
    }


def test_commas_and_excel_byte_order_mark(tmp_path):
    (tmp_path / "_validita.csv").write_text(
        "file,valido_dal,valido_fino_al_escluso\nsub/a.pdf,,2026-01-01\n", encoding="utf-8-sig"
    )
    assert read_validity(tmp_path) == {
        (tmp_path / "sub" / "a.pdf").resolve(): Period(None, date(2026, 1, 1))
    }


def test_no_file_means_no_periods(tmp_path):
    assert read_validity(tmp_path) == {}


@pytest.mark.parametrize(
    "rows, message",
    [
        ("a.pdf;2026-13-01;", "line 2: '2026-13-01' is not a date"),
        ("a.pdf;2026-03-01;2026-03-01", "line 2: the end (2026-03-01) is not after the start"),
        ("a.pdf;;\na.pdf;2026-01-01;", "line 3: a.pdf is listed twice"),
        (";2026-01-01;", "line 2: no file name"),
    ],
)
def test_mistakes_stop_with_the_line(tmp_path, rows, message):
    write(tmp_path, "file;valido_dal;valido_fino_al_escluso\n" + rows + "\n")
    with pytest.raises(ValidityError, match=re.escape(message)):
        read_validity(tmp_path)


def test_missing_columns_are_named(tmp_path):
    write(tmp_path, "file;dal\na.pdf;2026-01-01\n")
    with pytest.raises(ValidityError, match="missing columns valido_dal, valido_fino_al_escluso"):
        read_validity(tmp_path)


def test_every_folder_can_have_its_own_file(tmp_path):
    (tmp_path / "contratti").mkdir()
    write(tmp_path, "file;valido_dal;valido_fino_al_escluso\na.pdf;2026-01-01;\n")
    write(tmp_path / "contratti", "file;valido_dal;valido_fino_al_escluso\nb.pdf;;2027-01-01\n")
    assert set(read_all(tmp_path)) == {
        (tmp_path / "a.pdf").resolve(),
        (tmp_path / "contratti" / "b.pdf").resolve(),
    }

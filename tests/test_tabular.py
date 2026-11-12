import pytest

from manufacturing_rag.config import get_settings
from manufacturing_rag.ingestion.parsing import DocumentParser
from manufacturing_rag.ingestion.pipeline import Ingestor
from manufacturing_rag.ingestion.tabular import DATE, DECIMAL, INTEGER, TEXT, TableError, read_csv
from tests.fakes import FakeEmbedder, WordTokenizer

FATTURE = """numero_fattura,data,codice_cliente,cliente,quantita,imponibile
2025/0001,2025-12-01,1002,Trattori Lanzarin,3,132
2026/0002,2026-03-04,1042,Officina Bassan,2,374.50
2026/0003,2026-05-31,1042,Officina Bassan,1,44
"""


def write(tmp_path, text, name="fatture.csv", encoding="utf-8"):
    path = tmp_path / name
    path.write_text(text, encoding=encoding)
    return path


# === Reading ===


def test_columns_get_types_and_date_range(tmp_path):
    table = read_csv(write(tmp_path, FATTURE))

    types = {c.name: c.type for c in table.columns}
    assert types == {
        "numero_fattura": TEXT,
        "data": DATE,
        "codice_cliente": TEXT,  # an identifier, even though it is made of digits
        "cliente": TEXT,
        "quantita": INTEGER,
        "imponibile": DECIMAL,
    }
    data = next(c for c in table.columns if c.name == "data")
    assert (data.date_min, data.date_max) == ("2025-12-01", "2026-05-31")
    assert len(table.rows) == 3
    line, first = table.rows[0]
    assert line == 2
    assert first["imponibile"] == "132" and first["codice_cliente"] == "1002"


def test_italian_excel_export(tmp_path):
    text = "Data;Fornitore;Importo\n04/03/2026;Boccole Bronzo;1.234,50\n15/3/2026;Fanaleria;78,7\n"
    table = read_csv(write(tmp_path, text, encoding="cp1252"))

    assert [c.type for c in table.columns] == [DATE, TEXT, DECIMAL]
    assert [values["Importo"] for _, values in table.rows] == ["1234.50", "78.7"]
    assert [values["Data"] for _, values in table.rows] == ["2026-03-04", "2026-03-15"]


def test_codes_with_leading_zeros_stay_text(tmp_path):
    table = read_csv(write(tmp_path, "articolo,pezzi\n00123,4\n00456,1\n"))
    assert [c.type for c in table.columns] == [TEXT, INTEGER]
    assert table.rows[0][1]["articolo"] == "00123"


@pytest.mark.parametrize(
    "text, message",
    [
        (FATTURE.replace("2026-03-04", "2026-02-30"), "line 3, column data"),
        ("data,importo\n2026-01-31,10\n31/02/2026,5\n2026-03-01,7\n2026-03-02,1\n", "line 3"),
        ("a,b\n1,2\n3\n", "line 3: 1 values, expected 2"),
        ("a,a\n1,2\n", "duplicate column names: a"),
        ("a,\n1,2\n", "has no name"),
        ("a,b\n", "no data rows"),
        ("", "empty file"),
    ],
)
def test_broken_files_fail_instead_of_storing_wrong_data(tmp_path, text, message):
    with pytest.raises(TableError, match=message):
        read_csv(write(tmp_path, text))


def test_description_names_columns_and_period_without_all_rows(tmp_path):
    rows = "".join(f"2026/{i:04},2026-03-04,{1000 + i},Cliente {i},1,10\n" for i in range(50))
    table = read_csv(write(tmp_path, FATTURE.splitlines()[0] + "\n" + rows))
    description = table.describe()

    assert "50 righe" in description
    assert "data (date, dal 2026-03-04 al 2026-03-04)" in description
    assert "Cliente 2" in description and "Cliente 3" not in description  # 3 examples only
    assert "si calcolano sui dati completi" in description


# === Ingestion ===


@pytest.fixture
def ingestor(conn):
    settings = get_settings()
    return Ingestor(
        conn,
        DocumentParser(WordTokenizer()),
        FakeEmbedder(),
        settings.doc_code_pattern,
        settings.revision_pattern,
    )


def stored_tables(conn):
    return conn.execute(
        "select d.status, t.name, t.row_count, count(r.line)"
        " from data_tables t join documents d on d.id = t.document_id"
        " left join data_rows r on r.table_id = t.id"
        " group by 1, 2, 3, d.id order by d.id"
    ).fetchall()


def test_csv_is_stored_as_rows_with_one_search_chunk(conn, ingestor, tmp_path):
    [result] = ingestor.ingest(write(tmp_path, FATTURE), [1, 2])

    assert result.status == "added"
    assert result.detail.startswith("table, 3 rows (numero_fattura:text, data:date")
    assert stored_tables(conn) == [("active", "fatture", 3, 3)]
    chunks = conn.execute("select content from chunks").fetchall()
    assert len(chunks) == 1 and "Tabella dati fatture: 3 righe" in chunks[0][0]
    cells = conn.execute("select cells from data_rows order by line limit 1").fetchone()[0]
    assert cells["data"] == "2025-12-01"


def test_updated_csv_replaces_rows_and_broken_one_keeps_them(conn, ingestor, tmp_path):
    path = write(tmp_path, FATTURE)
    ingestor.ingest(path, [1])

    path.write_text(FATTURE + "2026/0004,2026-05-31,1077,F.lli Todesco,1,10\n")
    [updated] = ingestor.ingest(path, [1])
    assert updated.status == "updated"
    assert stored_tables(conn) == [("superseded", "fatture", 3, 3), ("active", "fatture", 4, 4)]

    path.write_text(FATTURE.replace("2026-03-04", "2026-02-30"))
    [broken] = ingestor.ingest(path, [1])
    assert broken.status == "error" and "not a valid date" in broken.detail
    assert stored_tables(conn)[-1] == ("active", "fatture", 4, 4)


def test_removed_csv_takes_its_rows_out_of_the_active_tables(conn, ingestor, tmp_path):
    folder = tmp_path / "dati"
    folder.mkdir()
    path = write(folder, FATTURE)
    ingestor.ingest(folder, [1])
    path.unlink()

    [archived] = ingestor.ingest(folder, [1])
    assert archived.status == "archived"
    assert stored_tables(conn) == [("archived", "fatture", 3, 3)]

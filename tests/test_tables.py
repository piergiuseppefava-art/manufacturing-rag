from datetime import date
from decimal import Decimal

import pytest

from manufacturing_rag.config import get_settings
from manufacturing_rag.ingestion.parsing import DocumentParser
from manufacturing_rag.ingestion.pipeline import Ingestor
from manufacturing_rag.retrieval.tables import (
    Calculation,
    CalculationError,
    calculate,
    comparison,
    readable_tables,
)
from tests.fakes import FakeEmbedder, WordTokenizer

FATTURE = """numero_fattura,data,codice_cliente,cliente,imponibile
2026/0001,2026-02-27,1002,Trattori Lanzarin,100
2026/0002,2026-03-01,1042,Officina Bassan,200.50
2026/0003,2026-03-15,1042,Officina Bassan,50
2026/0004,2026-05-31,1077,F.lli Todesco,1000
2026/0005,2026-06-01,1301,Ricambi Marostica,7
"""

RISERVATA = """data,margine
2026-03-01,18
"""


@pytest.fixture
def tables(conn, tmp_path):
    settings = get_settings()
    ingestor = Ingestor(
        conn,
        DocumentParser(WordTokenizer()),
        FakeEmbedder(),
        settings.doc_code_pattern,
        settings.revision_pattern,
    )
    (tmp_path / "fatture.csv").write_text(FATTURE)
    (tmp_path / "margini.csv").write_text(RISERVATA)
    ingestor.ingest(tmp_path / "fatture.csv", [1, 2])
    ingestor.ingest(tmp_path / "margini.csv", [])  # level 3 only
    return conn


MARCH_TO_MAY = {"date_from": date(2026, 3, 1), "date_to": date(2026, 6, 1)}


def test_distinct_customers_in_a_period_excludes_the_end_date(tables):
    result = calculate(
        tables, Calculation("fatture", "count_distinct", "codice_cliente", **MARCH_TO_MAY), 1
    )
    assert (result.value, result.rows) == (2, 3)  # 1042 twice, 1077; not 06-01, not 02-27
    assert result.date_column == "data"
    text = result.describe()
    assert "valori distinti di codice_cliente" in text
    assert "dal 2026-03-01 al 2026-06-01 escluso (dal 1 marzo 2026 al 31 maggio 2026 compreso)" in (
        text
    )
    assert text.endswith("-> 2 (righe considerate: 3)")


def test_sum_and_count_rows_with_filter(tables):
    total = calculate(tables, Calculation("fatture", "sum", "imponibile", **MARCH_TO_MAY), 2)
    assert total.value == Decimal("1250.50")
    assert "-> 1250.50 (1.250,50)" in total.describe()

    rows = calculate(
        tables, Calculation("fatture", "count_rows", filters=(("codice_cliente", "1042"),)), 3
    )
    assert rows.value == 2


def test_comparison_is_computed_not_left_to_the_model(tables):
    def suppliers(start, end):
        return calculate(
            tables,
            Calculation("fatture", "count_rows", date_from=start, date_to=end),
            1,
        )

    before = suppliers(date(2026, 2, 1), date(2026, 3, 1))
    after = suppliers(date(2026, 3, 1), date(2026, 6, 1))
    assert comparison(before, after) == "da 1 a 3: differenza 2, variazione 200%"


def test_comparison_of_different_measures_is_refused(tables):
    rows = calculate(tables, Calculation("fatture", "count_rows"), 1)
    total = calculate(tables, Calculation("fatture", "sum", "imponibile"), 1)
    assert comparison(rows, total) is None


def test_access_levels_apply_to_tables(tables):
    assert [t.name for t in readable_tables(tables, 1)] == ["fatture"]
    assert [t.name for t in readable_tables(tables, 3)] == ["fatture", "margini"]
    assert readable_tables(tables, None) == []
    with pytest.raises(CalculationError, match="no table named 'margini'"):
        calculate(tables, Calculation("margini", "sum", "margine"), 1)
    assert calculate(tables, Calculation("margini", "sum", "margine"), 3).value == 18


@pytest.mark.parametrize(
    "calculation, message",
    [
        (Calculation("fatture", "sum", "cliente"), "not a number column"),
        (Calculation("fatture", "count_distinct", "provincia"), "no column 'provincia'"),
        (Calculation("fatture", "average", "imponibile"), "operation must be one of"),
        (
            Calculation(
                "fatture", "count_rows", date_from=date(2026, 6, 1), date_to=date(2026, 3, 1)
            ),
            "starts after it ends",
        ),
        (
            Calculation("fatture", "count_rows", filters=(("x'); drop table chunks; --", "1"),)),
            "no column",
        ),
        (Calculation("fatture; drop table chunks", "count_rows"), "no table named"),
    ],
)
def test_invalid_calculations_are_refused(tables, calculation, message):
    with pytest.raises(CalculationError, match=message):
        calculate(tables, calculation, 3)


def test_filter_values_are_parameters_not_sql(tables):
    result = calculate(
        tables, Calculation("fatture", "count_rows", filters=(("cliente", "x' or '1'='1"),)), 3
    )
    assert result.value == 0
    assert tables.execute("select count(*) from chunks").fetchone()[0] == 2


def test_superseded_table_is_not_counted(tables, tmp_path):
    settings = get_settings()
    ingestor = Ingestor(
        tables,
        DocumentParser(WordTokenizer()),
        FakeEmbedder(),
        settings.doc_code_pattern,
        settings.revision_pattern,
    )
    (tmp_path / "fatture.csv").write_text(FATTURE.splitlines()[0] + "\n" + FATTURE.splitlines()[1])
    ingestor.ingest(tmp_path / "fatture.csv", [1, 2])
    assert calculate(tables, Calculation("fatture", "count_rows"), 1).value == 1

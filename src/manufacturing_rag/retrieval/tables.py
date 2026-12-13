# Calculations on Data Tables
# Counts and sums over the complete rows of a table (course: the `conta`
# command, lessons 4.3-4.4). The SQL is always built here: table and column
# names are checked against the stored tables and passed as parameters, so
# whoever asks for a calculation (a model, a test) never writes SQL.
#
# Every result states table, operation, column, period and filters, so a
# number in an answer can be traced to exactly what was computed
# (lesson 1.3: "for a count you need period, column and operation").

from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import PurePath
from typing import Literal

import psycopg
from psycopg import sql

from manufacturing_rag.answering.verification import CURRENCIES, units_in
from manufacturing_rag.db.connection import LEVELS, as_level
from manufacturing_rag.ingestion.tabular import DATE, DECIMAL, INTEGER

Operation = Literal["count_rows", "count_distinct", "sum"]
OPERATIONS: tuple[str, ...] = ("count_rows", "count_distinct", "sum")

_MONTHS = (
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre"
).split()


_CURRENCY_SYMBOL = {"EUR": "€"}


def currency_of(column: str) -> str | None:
    """The currency a column's name states ("importo_eur", "prezzo (€)",
    "costo USD"), written as an answer would write it. None when the name
    states none: "imponibile" is money, but in which currency the file does
    not say, and the values cannot (a "€" in them makes the column text)."""
    found = units_in(column.replace("_", " ")) & CURRENCIES
    if len(found) != 1:
        return None
    [currency] = found
    return _CURRENCY_SYMBOL.get(currency, currency)


class CalculationError(ValueError):
    """The calculation cannot be run as asked; the message says why."""


@dataclass(frozen=True)
class TableInfo:
    name: str
    columns: dict[str, str]  # name -> type
    date_ranges: dict[str, tuple[str, str]]  # date column -> (first, last)
    row_count: int
    document_id: int = 0  # the CSV file it comes from, for citations
    source_id: str = ""

    def describe(self) -> str:
        columns = []
        for name, type_ in self.columns.items():
            label = name + f" ({type_}"
            if name in self.date_ranges:
                first, last = self.date_ranges[name]
                label += f", from {first} to {last}"
            columns.append(label + ")")
        return f"{self.name}: {self.row_count} rows; columns: " + ", ".join(columns)


@dataclass(frozen=True)
class Calculation:
    table: str
    operation: Operation
    column: str | None = None  # required for count_distinct and sum
    date_from: date | None = None  # included
    date_to: date | None = None  # excluded
    date_column: str | None = None  # default: the table's only date column
    filters: tuple[tuple[str, str], ...] = ()  # (column, value): equality on text


@dataclass(frozen=True)
class CalculationResult:
    calculation: Calculation
    value: int | Decimal
    rows: int  # rows in the period and filters
    date_column: str | None

    def describe(self) -> str:
        """The result as the model reads it: what was computed, then the value."""
        c = self.calculation
        what = {
            "count_rows": "numero di righe",
            "count_distinct": f"numero di valori distinti di {c.column}",
            "sum": f"somma di {c.column}",
        }[c.operation]
        parts = [f"tabella {c.table}: {what}"]
        if self.date_column and (c.date_from or c.date_to):
            parts.append(f"{self.date_column} {period_text(c.date_from, c.date_to)}")
        for column, value in c.filters:
            parts.append(f"{column} = {value}")
        value = _number(self.value, self.unit)
        return "; ".join(parts) + f" -> {value} (righe considerate: {self.rows})"

    @property
    def unit(self) -> str | None:
        """The currency of a sum of money, when the column name states it."""
        c = self.calculation
        return currency_of(c.column) if c.operation == "sum" and c.column else None


def comparison(first: CalculationResult, second: CalculationResult) -> str | None:
    """Change from the first result to the second, computed here so the model
    never does arithmetic. None when the two are not the same measure."""
    a, b = first.calculation, second.calculation
    if (a.table, a.operation, a.column, a.filters) != (b.table, b.operation, b.column, b.filters):
        return None
    difference = second.value - first.value
    unit = first.unit
    text = (
        f"da {_number(first.value, unit)} a {_number(second.value, unit)}: "
        f"differenza {_number(difference, unit)}"
    )
    if first.value:
        percent = Decimal(difference) * 100 / Decimal(first.value)
        rounded = percent.quantize(Decimal("0.1"))
        shown = str(int(rounded)) if rounded == int(rounded) else str(rounded).replace(".", ",")
        text += f", variazione {shown}%"
    return text


def readable_tables(conn: psycopg.Connection, user_level: int | None) -> list[TableInfo]:
    """Active tables that a user of `user_level` may read."""
    if user_level not in LEVELS:  # None or unknown: reads nothing
        return []
    with as_level(conn, user_level):
        rows = conn.execute(
            """
            select t.name, t.column_types, t.row_count, d.id, d.source_id
            from data_tables t join documents d on d.id = t.document_id
            where d.status = 'active' and can_read(d.allowed_levels, %s::smallint)
            order by t.name
            """,
            (user_level,),
        ).fetchall()
    tables = [
        TableInfo(
            name,
            {c["name"]: c["type"] for c in columns},
            {c["name"]: (c["date_min"], c["date_max"]) for c in columns if c.get("date_min")},
            row_count,
            document_id,
            source_id,
        )
        for name, columns, row_count, document_id, source_id in rows
    ]
    return _unique_names(tables)


def _unique_names(tables: list[TableInfo]) -> list[TableInfo]:
    """Tables that share a file name (fatture.csv in two folders) are named
    after their folder: "fatture (archivio-2025)". Calculations pick a table
    by this name, so one name never stands for the rows of two files. With
    the same folder name too, the document id tells them apart."""
    by_name: dict[str, list[TableInfo]] = {}
    for table in tables:
        by_name.setdefault(table.name, []).append(table)
    renamed: dict[int, str] = {}
    for name, group in by_name.items():
        if len(group) == 1:
            continue
        folders = [PurePath(t.source_id).parent.parts for t in group]
        for depth in range(1, max(len(f) for f in folders) + 1):
            labels = ["/".join(f[-depth:]) for f in folders]
            if all(labels) and len(set(labels)) == len(labels):
                break
        else:
            labels = [f"documento {t.document_id}" for t in group]
        for table, label in zip(group, labels, strict=True):
            renamed[table.document_id] = f"{name} ({label})"
    return [replace(t, name=renamed.get(t.document_id, t.name)) for t in tables]


def calculate(
    conn: psycopg.Connection, calculation: Calculation, user_level: int | None
) -> CalculationResult:
    c = calculation
    tables = {t.name: t for t in readable_tables(conn, user_level)}
    table = tables.get(c.table)
    if table is None:  # missing and forbidden look the same
        raise CalculationError(f"no table named {c.table!r} is available")
    if c.operation not in OPERATIONS:
        raise CalculationError(f"operation must be one of {', '.join(OPERATIONS)}")
    if c.operation != "count_rows":
        if c.column not in table.columns:
            raise CalculationError(f"{c.table} has no column {c.column!r}")
        if c.operation == "sum" and table.columns[c.column] not in (INTEGER, DECIMAL):
            raise CalculationError(f"{c.column} is not a number column")

    date_column = None
    if c.date_from or c.date_to:
        date_columns = [n for n, t in table.columns.items() if t == DATE]
        date_column = c.date_column or (date_columns[0] if len(date_columns) == 1 else None)
        if date_column not in date_columns:
            raise CalculationError(
                f"name the date column of the period: {', '.join(date_columns) or 'none'}"
            )
        if c.date_from and c.date_to and c.date_from >= c.date_to:
            raise CalculationError("the period starts after it ends")
    for column, _ in c.filters:
        if column not in table.columns:
            raise CalculationError(f"{c.table} has no column {column!r}")

    conditions = [
        sql.SQL("d.status = 'active'"),
        sql.SQL("can_read(d.allowed_levels, {}::smallint)").format(sql.Literal(user_level)),
        # The table's own document: another file with the same name is
        # another table (see _unique_names).
        sql.SQL("d.id = {}").format(sql.Literal(table.document_id)),
    ]
    if c.date_from:
        conditions.append(
            sql.SQL("(r.cells->>{})::date >= {}").format(
                sql.Literal(date_column), sql.Literal(c.date_from)
            )
        )
    if c.date_to:
        conditions.append(
            sql.SQL("(r.cells->>{})::date < {}").format(
                sql.Literal(date_column), sql.Literal(c.date_to)
            )
        )
    for column, value in c.filters:
        conditions.append(
            sql.SQL("r.cells->>{} = {}").format(sql.Literal(column), sql.Literal(value.strip()))
        )

    if c.operation == "count_rows":
        measure = sql.SQL("count(*)")
    elif c.operation == "count_distinct":
        measure = sql.SQL("count(distinct r.cells->>{})").format(sql.Literal(c.column))
    else:
        measure = sql.SQL("coalesce(sum((r.cells->>{})::numeric), 0)").format(sql.Literal(c.column))
    query = sql.SQL(
        "select {}, count(*) from data_rows r"
        " join data_tables t on t.id = r.table_id"
        " join documents d on d.id = t.document_id where {}"
    ).format(measure, sql.SQL(" and ").join(conditions))
    with as_level(conn, user_level):
        value, rows = conn.execute(query).fetchone()
    return CalculationResult(c, value, rows, date_column)


def period_text(start: date | None, end: date | None) -> str:
    """ISO dates for traceability, words for the answer: the model may write
    either, and the number check accepts only numbers present here."""
    last = end - timedelta(days=1) if end else None
    if start and last:
        return (
            f"dal {start.isoformat()} al {end.isoformat()} escluso "
            f"(dal {_words(start)} al {_words(last)} compreso)"
        )
    if start:
        return f"dal {start.isoformat()} ({_words(start)}) in poi"
    return f"prima del {end.isoformat()} (fino al {_words(last)} compreso)"


def _words(day: date) -> str:
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def _number(value: int | Decimal, unit: str | None = None) -> str:
    """Plain and Italian forms, e.g. 221781.00 (221.781,00), with the unit
    after each: 221781.00 € (221.781,00 €)."""
    after = f" {unit}" if unit else ""
    if isinstance(value, Decimal) and value != value.to_integral_value():
        plain = f"{value:.2f}"
        integer, decimals = plain.split(".")
        italian = f"{int(integer):,}".replace(",", ".") + f",{decimals}"
        return f"{plain}{after} ({italian}{after})"
    whole = int(value)
    if abs(whole) < 1000:
        return f"{whole}{after}"
    return f"{whole}{after} ({whole:,}".replace(",", ".") + f"{after})"

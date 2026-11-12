# Data Tables
# A CSV export (invoices, purchases...) is data to compute on, not text to
# search (course lessons 4.2 and 8.1: "for sums and counts use verifiable
# queries on the data, not the selection of passages"). Every row is kept
# with typed values; the search index gets one chunk that describes the
# table, so a question can still find out that it exists.
#
# A value that breaks its column's type (an impossible date such as
# 2026-02-30, a word in an amount column) fails the whole file: the previous
# version stays active instead of being replaced by wrong numbers.

import csv
import io
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

# Column types. Values are stored as canonical strings (ISO dates, plain
# decimals) and cast to the type when computing.
DATE, INTEGER, DECIMAL, TEXT = "date", "integer", "decimal", "text"

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ITALIAN_DATE = re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$")
_INTEGER = re.compile(r"^-?\d+$")
_DOT_DECIMAL = re.compile(r"^-?\d+(\.\d+)?$")
_COMMA_DECIMAL = re.compile(r"^-?\d{1,3}(\.\d{3})*(,\d+)?$|^-?\d+(,\d+)?$")
# Identifiers, even when they are made of digits: never added up.
_CODE_NAME = re.compile(r"^(codice|cod|numero|num|id|matricola|partita)(_|$)|_(id|code)$", re.I)
# A column counts as a date column when most of its values look like dates:
# then every value must be a real date.
_DATE_SHARE = 0.8

EXAMPLE_ROWS = 3


class TableError(ValueError):
    """The file cannot be stored as a table without inventing or losing data."""


@dataclass(frozen=True)
class Column:
    name: str
    type: str
    date_min: str | None = None  # date columns: first and last date present
    date_max: str | None = None


@dataclass(frozen=True)
class Table:
    name: str  # file name without extension
    columns: tuple[Column, ...]
    rows: tuple[tuple[int, dict[str, str | None]], ...]  # (line in the file, values)

    def describe(self) -> str:
        """The single chunk the search index gets for this table."""
        parts = []
        for column in self.columns:
            label = "codice/testo" if column.type == TEXT else column.type
            if column.date_min:
                label += f", dal {column.date_min} al {column.date_max}"
            parts.append(f"{column.name} ({label})")
        lines = [
            f"Tabella dati {self.name}: {len(self.rows)} righe.",
            "Colonne: " + "; ".join(parts) + ".",
            "Esempi di righe:",
        ]
        for _, values in self.rows[:EXAMPLE_ROWS]:
            lines.append(", ".join(f"{k}={v}" for k, v in values.items() if v is not None))
        lines.append(
            "Conteggi, somme e totali su questa tabella si calcolano sui dati completi, "
            "non da questo riepilogo."
        )
        return "\n".join(lines)


def read_csv(path: Path) -> Table:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")  # Excel on Windows, "Save as CSV"
    if not text.strip():
        raise TableError("empty file")

    first_line = text.lstrip().splitlines()[0]
    try:
        dialect = csv.Sniffer().sniff(first_line, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    header = [name.strip() for name in next(reader)]
    if any(not name for name in header):
        raise TableError("a column has no name in the first row")
    duplicates = sorted({n for n in header if header.count(n) > 1})
    if duplicates:
        raise TableError(f"duplicate column names: {', '.join(duplicates)}")

    raw_rows: list[tuple[int, list[str]]] = []
    for line, cells in enumerate(reader, start=2):
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != len(header):
            raise TableError(f"line {line}: {len(cells)} values, expected {len(header)}")
        raw_rows.append((line, [cell.strip() for cell in cells]))
    if not raw_rows:
        raise TableError("no data rows")

    columns = []
    converters = []
    for index, name in enumerate(header):
        values = [(line, cells[index]) for line, cells in raw_rows if cells[index]]
        column, convert = _column(name, values)
        columns.append(column)
        converters.append(convert)

    rows = tuple(
        (
            line,
            {
                name: (convert(cell) if cell else None)
                for name, convert, cell in zip(header, converters, cells, strict=True)
            },
        )
        for line, cells in raw_rows
    )
    return Table(path.stem, tuple(columns), rows)


def _column(name: str, values: list[tuple[int, str]]):
    """The column's type and a converter to its canonical string."""
    if not values:
        return Column(name, TEXT), str

    looks_like_date = [v for _, v in values if _ISO_DATE.match(v) or _ITALIAN_DATE.match(v)]
    if len(looks_like_date) >= _DATE_SHARE * len(values):
        dates = []
        for line, value in values:
            parsed = _parse_date(value)
            if parsed is None:
                raise TableError(f"line {line}, column {name}: {value!r} is not a valid date")
            dates.append(parsed)
        return (
            Column(name, DATE, min(dates).isoformat(), max(dates).isoformat()),
            lambda v: _parse_date(v).isoformat(),
        )

    texts = [v for _, v in values]
    is_code = bool(_CODE_NAME.search(name)) or any(
        len(v) > 1 and v.startswith("0") and v.isdigit() for v in texts
    )
    if is_code:
        return Column(name, TEXT), str
    if all(_INTEGER.match(v) for v in texts):
        return Column(name, INTEGER), lambda v: str(int(v))
    if all(_DOT_DECIMAL.match(v) for v in texts):
        return Column(name, DECIMAL), lambda v: str(Decimal(v))
    if any("," in v for v in texts) and all(_COMMA_DECIMAL.match(v) for v in texts):
        return Column(name, DECIMAL), lambda v: str(Decimal(v.replace(".", "").replace(",", ".")))
    return Column(name, TEXT), str


def _parse_date(value: str) -> date | None:
    try:
        if _ISO_DATE.match(value):
            return date.fromisoformat(value)
        if _ITALIAN_DATE.match(value):
            day, month, year = (int(part) for part in value.split("/"))
            return date(year, month, day)
    except (ValueError, InvalidOperation):
        return None
    return None

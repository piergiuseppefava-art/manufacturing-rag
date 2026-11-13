# Validity Periods
# A "_validita.csv" file in a folder gives the period in which each listed
# file is valid: from valid_from (included) to valid_to (excluded). It is
# written by whoever manages the documents, can be edited with Excel, and is
# read on every ingestion run, so dates change without reading documents again.
# Files not listed are valid without limits.

import csv
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

VALIDITY_FILE = "_validita.csv"
COLUMNS = ("file", "valido_dal", "valido_fino_al_escluso")


class ValidityError(ValueError):
    """The validity file cannot be used; the message says where and why."""


@dataclass(frozen=True)
class Period:
    valid_from: date | None = None
    valid_to: date | None = None  # excluded

    def __str__(self) -> str:
        start = self.valid_from.isoformat() if self.valid_from else "..."
        end = self.valid_to.isoformat() if self.valid_to else "..."
        return f"valid {start} to {end} (excluded)"


ALWAYS = Period()


def _date(value: str, where: str) -> date | None:
    value = value.strip()
    if not value:
        return None
    for pattern in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, pattern).date()
        except ValueError:
            continue
    raise ValidityError(f"{where}: {value!r} is not a date (use 2026-03-01 or 01/03/2026)")


def read_validity(folder: Path) -> dict[Path, Period]:
    """Periods from folder/_validita.csv, keyed by resolved file path; {} if
    there is no such file. Paths are relative to the folder; ';' or ','
    separate the columns. Extra columns (notes) are ignored."""
    path = folder / VALIDITY_FILE
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8-sig")
    first_line = text.splitlines()[0] if text.strip() else ""
    delimiter = ";" if first_line.count(";") >= first_line.count(",") else ","
    reader = csv.reader(text.splitlines(), delimiter=delimiter)
    header = [name.strip().lower() for name in next(reader, [])]
    missing = [name for name in COLUMNS if name not in header]
    if missing:
        raise ValidityError(f"{path}: missing columns {', '.join(missing)}")
    index = {name: header.index(name) for name in COLUMNS}

    periods: dict[Path, Period] = {}
    for line, cells in enumerate(reader, start=2):
        if not any(cell.strip() for cell in cells):
            continue
        cells = cells + [""] * (len(header) - len(cells))
        where = f"{path.name} line {line}"
        name = cells[index["file"]].strip()
        if not name:
            raise ValidityError(f"{where}: no file name")
        period = Period(
            _date(cells[index["valido_dal"]], where),
            _date(cells[index["valido_fino_al_escluso"]], where),
        )
        if period.valid_from and period.valid_to and period.valid_to <= period.valid_from:
            raise ValidityError(f"{where}: the end ({period.valid_to}) is not after the start")
        file = (folder / name).resolve()
        if file in periods:
            raise ValidityError(f"{where}: {name} is listed twice")
        periods[file] = period
    return periods


def read_all(root: Path) -> dict[Path, Period]:
    """Periods from every _validita.csv under root (root included)."""
    periods: dict[Path, Period] = {}
    for path in sorted(root.rglob(VALIDITY_FILE)):
        periods.update(read_validity(path.parent))
    return periods

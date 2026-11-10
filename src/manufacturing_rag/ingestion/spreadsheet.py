# Spreadsheets
# Excel files are read here, not by docling. Each row becomes a text of its own
# with the column names ("Codice: PD-15040 · Scaffale: C-07"), so a single row
# can be found and understood without the rest of the table. Hand-made sheets
# are handled as far as their structure can be recognised: rows above the
# header, two-row headers, blank rows, several tables in one sheet.
#
# Hidden sheets, columns and rows are never read: whoever hid them did not
# mean to show them. They are reported as warnings instead.
#
# Nothing visible is dropped: what does not fit a table is kept as a note.

from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

NOTES_PER_BLOCK = 20


@dataclass(frozen=True)
class SheetBlock:
    sheet: str
    text: str  # starts with where it comes from: sheet and row


def read_workbook(path: Path) -> tuple[list[SheetBlock], list[str]]:
    """The visible content of every visible sheet, and what to warn about."""
    values = load_workbook(path, data_only=True)  # formulas as their saved result
    formulas = load_workbook(path)
    blocks: list[SheetBlock] = []
    warnings: list[str] = []
    for sheet in values.worksheets:
        if sheet.sheet_state != "visible":
            warnings.append(f'hidden sheet "{sheet.title}" not indexed')
            continue
        reader = _SheetReader(sheet, formulas[sheet.title])
        blocks += reader.blocks()
        warnings += reader.warnings
    return blocks, warnings


def _text(value: object) -> str:
    if isinstance(value, datetime):
        if value.time() == time(0):
            return value.strftime("%d/%m/%Y")
        return value.strftime("%d/%m/%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return " ".join(str(value).split())


def _is_label(value: object) -> bool:
    return isinstance(value, str) and not any(ch.isdigit() for ch in value)


def _header_like(cells: dict[int, object]) -> bool:
    """Column names: all text, and mostly without digits (codes and dates are data)."""
    if len(cells) < 2 or not all(isinstance(v, str) for v in cells.values()):
        return False
    return sum(_is_label(v) for v in cells.values()) > len(cells) / 2


class _SheetReader:
    def __init__(self, sheet: Worksheet, formulas: Worksheet):
        self.sheet = sheet
        self.warnings: list[str] = []
        hidden_columns = {
            index
            for dimension in sheet.column_dimensions.values()
            if dimension.hidden
            for index in range(dimension.min, dimension.max + 1)
        }
        hidden_rows = {index for index, row in sheet.row_dimensions.items() if row.hidden}

        # Visible, non-empty cells: {row: {column: value}}.
        self.rows: dict[int, dict[int, object]] = {}
        self.bold: set[tuple[int, int]] = set()
        skipped_columns: set[int] = set()
        skipped_rows: set[int] = set()
        unsaved_formulas = 0
        for row in sheet.iter_rows():
            for cell in row:
                value = cell.value
                if value is None or (isinstance(value, str) and not value.strip()):
                    formula = formulas.cell(cell.row, cell.column).value
                    if isinstance(formula, str) and formula.startswith("="):
                        unsaved_formulas += 1
                    continue
                if cell.column in hidden_columns:
                    skipped_columns.add(cell.column)
                elif cell.row in hidden_rows:
                    skipped_rows.add(cell.row)
                else:
                    self.rows.setdefault(cell.row, {})[cell.column] = value
                    if cell.font is not None and cell.font.b:
                        self.bold.add((cell.row, cell.column))

        # A merged cell holds its value in the top-left corner only. Downwards
        # the value is repeated (a customer written once for three visits);
        # sideways the width is remembered, for two-row headers.
        self.span: dict[tuple[int, int], int] = {}
        for merged in sheet.merged_cells.ranges:
            value = self.rows.get(merged.min_row, {}).get(merged.min_col)
            if value is None:
                continue
            for row in range(merged.min_row, merged.max_row + 1):
                if row not in hidden_rows:
                    self.rows.setdefault(row, {})[merged.min_col] = value
                    self.span[(row, merged.min_col)] = merged.max_col

        name = sheet.title
        if skipped_columns:
            letters = ", ".join(get_column_letter(c) for c in sorted(skipped_columns))
            self.warnings.append(f'hidden column(s) {letters} in sheet "{name}" not indexed')
        if skipped_rows:
            self.warnings.append(f'{len(skipped_rows)} hidden row(s) in sheet "{name}" not indexed')
        if unsaved_formulas:
            self.warnings.append(
                f'{unsaved_formulas} formula(s) in sheet "{name}" have no saved result: '
                "open and save the file in Excel"
            )

    def blocks(self) -> list[SheetBlock]:
        name = self.sheet.title
        blocks: list[SheetBlock] = []
        notes: list[str] = []
        header: dict[int, str] = {}
        after_break = True  # the previous row was blank or a lone cell
        after_lone_cell = False
        skip_row = None
        unstructured = 0

        previous = 0
        for number in sorted(self.rows):
            cells = self.rows[number]
            if number == skip_row:
                previous = number
                continue
            if number > previous + 1:
                after_break, after_lone_cell = True, False
            previous = number

            if len(cells) == 1:  # a title, a group label, a remark
                ((column, value),) = cells.items()
                notes.append(f"{get_column_letter(column)}{number}: {_text(value)}")
                after_break = after_lone_cell = True
                continue

            if _header_like(cells) and self._starts_table(
                number, cells, header, after_break, after_lone_cell
            ):
                header, second_row = self._header(number, cells)
                skip_row = number + 1 if second_row else None
                after_break = after_lone_cell = False
                continue
            after_break = after_lone_cell = False

            if not header:
                unstructured += 1
                line = " | ".join(_text(cells[c]) for c in sorted(cells))
                blocks.append(SheetBlock(name, f"Foglio: {name}, riga {number}\n{line}"))
                continue

            fields = [f"{header[c]}: {_text(cells[c])}" for c in sorted(cells) if c in header]
            for column in sorted(set(cells) - set(header)):  # outside the table
                notes.append(f"{get_column_letter(column)}{number}: {_text(cells[column])}")
            if fields:
                blocks.append(
                    SheetBlock(name, f"Foglio: {name}, riga {number}\n" + " · ".join(fields))
                )

        if unstructured:
            self.warnings.append(
                f'{unstructured} row(s) in sheet "{name}" have no recognisable header: '
                "indexed as plain rows, check the file"
            )
        for start in range(0, len(notes), NOTES_PER_BLOCK):
            lines = "\n".join(notes[start : start + NOTES_PER_BLOCK])
            blocks.append(SheetBlock(name, f"Foglio: {name}, note fuori tabella\n{lines}"))
        return blocks

    def _starts_table(
        self,
        number: int,
        cells: dict[int, object],
        header: dict[int, str],
        after_break: bool,
        after_lone_cell: bool,
    ) -> bool:
        """The first header-like row is a header. A later one is the header of
        another table only after a break, and with a sign that it is not data:
        bold, a title right above it, or columns the current table lacks."""
        if not header:
            return True
        if not after_break:
            return False
        bold = all((number, column) in self.bold for column in cells)
        return bold or after_lone_cell or not set(cells) <= set(header)

    def _header(self, number: int, cells: dict[int, object]) -> tuple[dict[int, str], bool]:
        """Column names from the header row, joined with the row below when the
        header has cells merged sideways ("Giacenza" over "Sede" and "Furgoni")."""
        names = {column: _text(value) for column, value in cells.items()}
        spans = {c: self.span[(number, c)] for c in cells if self.span.get((number, c), c) > c}
        below = self.rows.get(number + 1, {})
        if not spans or not all(isinstance(v, str) for v in below.values()):
            return names, False
        top = dict(names)
        for column, last in spans.items():
            for covered in range(column, last + 1):
                top[covered] = names[column]
        joined = {}
        for column in sorted(set(top) | set(below)):
            upper, lower = top.get(column), below.get(column)
            lower = _text(lower) if lower is not None else None
            if lower is None or lower == upper:
                joined[column] = upper
            else:
                joined[column] = f"{upper} {lower}" if upper else lower
        return joined, True

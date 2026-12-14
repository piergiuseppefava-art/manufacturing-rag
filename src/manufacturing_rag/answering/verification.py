# Answer Verification
# Deterministic checks on every generated answer, before a user sees it.
# A torque, pressure or interval that does not appear in the cited passages
# is treated as invented: the answer is withheld.
#
# Principle: the text of the SOURCES is read generously, the text of the
# ANSWER strictly. A source may be badly extracted ("per12mesi") or write a
# unit once for two numbers ("6 bar (min 5,5)", "5,5-6 bar"): reading it
# generously finds every value it really states. The answer is what the user
# reads: each value in it must be what it looks like, so "DX400" in an
# answer is a code and nothing else.
#
# A measured value (a number with its unit: "50 Nm", "6 bar", "4.000 ore")
# must be in the text of a cited passage with the same unit: "45 bar" is not
# backed by "45 Nm". In a table the unit may stand in the column header
# ("| Coppia (Nm) |" over "| 49 |") or in the label of an Excel row
# ("Coppia (Nm): 49"). Pieces and currencies are the exception: "4 pezzi" is
# also backed by a bare "Giacenza Sede: 4", as stock rows and totals are
# written (see unsupported_numbers).
#
# A number WITHOUT a unit in the answer is not a free pass: "serrati a 80"
# must not borrow the 80 of "80 Nm" in the question, nor "a 45" the 45 of
# "Coppia: 45 Nm" in a source. It is backed by the sources only where they
# write it without a unit or as a code ("Scaffale: 7", "PD-15040"), and by
# the question and the source labels only as a code (DX400, M10, MAN-400), a
# page, a revision, a date, or the same name and number ("pressa 3" in the
# question and in the answer).

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

_CITATION = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")
_LIST_MARKER = re.compile(r"^\s*\d+[.)]\s", re.MULTILINE)  # "1. Stop the press"
_INLINE_ITEM = re.compile(r"(?<![\w.,])(\d{1,2})[.)](?=\s)")  # "...: 1) stop 2) lock"
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

# Units, each spelling with the unit it stands for: "ore" and "h" are the
# same unit, "Vdc" is volts. Case is ignored, except for amperes: "16 A" is a
# current, "da 2 a 4" is Italian.
_UNIT_SPELLINGS: dict[str, tuple[str, ...]] = {
    "Nm": ("n·m", "nm"),
    "kN": ("kn",),
    "N": ("n",),
    "mbar": ("mbar",),
    "bar": ("bar",),
    "MPa": ("mpa",),
    "kPa": ("kpa",),
    "Pa": ("pa",),
    "psi": ("psi",),
    "°C": ("°c",),
    "°F": ("°f",),
    "°": ("°",),
    "µm": ("µm", "um"),
    "mm²": ("mm²", "mm2"),
    "mm": ("mm",),
    "cm": ("cm",),
    "km": ("km",),
    "m": ("m",),
    "ml": ("ml",),
    "l": ("lt", "litri", "litro", "litres", "liters", "l"),
    "kg": ("kg",),
    "g": ("g",),
    "t": ("t",),
    "rpm": ("rpm", "giri/min", "giri"),
    "kHz": ("khz",),
    "Hz": ("hz",),
    "kVA": ("kva",),
    "kW": ("kw",),
    "W": ("w",),
    "V": ("vac", "vdc", "v"),
    "Nl/min": ("nl/min",),
    "l/min": ("l/min",),
    "m³/h": ("m³/h", "m3/h"),
    "h": ("ore", "ora", "hours", "hour", "h"),
    "min": ("minuti", "minuto", "minutes", "min"),
    "s": ("secondi", "secondo", "seconds", "sec", "s"),
    "d": ("giorni", "giorno", "gg", "days"),
    "wk": ("settimane", "settimana", "weeks"),
    "mo": ("mesi", "mese", "months"),
    "y": ("anni", "anno", "years"),
    "cycles": ("cicli", "cycles"),
    "pcs": ("pezzi", "pz", "pcs", "pieces", "unità", "units"),
    "EUR": ("euro", "eur", "€"),
    "USD": ("usd",),
    "%": ("%",),
    "dB": ("db",),
    "Ω": ("ω", "ohm"),
    "ppm": ("ppm",),
    "cv": ("cv",),
    "lux": ("lux",),
}
_CASE_SENSITIVE_UNITS: dict[str, tuple[str, ...]] = {"mA": ("mA",), "A": ("A",)}

# Counts and money: written with a unit in an answer ("4 pezzi", "250 €"), as
# a bare number in the passage ("Giacenza Sede: 4", a calculated total). For
# these, the number without a unit is enough: see unsupported_numbers.
UNITS_BACKED_BY_NUMBER = frozenset({"pcs", "EUR", "USD"})
CURRENCIES = frozenset({"EUR", "USD"})

_UNIT_OF = {s: unit for unit, spellings in _UNIT_SPELLINGS.items() for s in spellings}
_EXACT_UNIT_OF = {s: unit for unit, spellings in _CASE_SENSITIVE_UNITS.items() for s in spellings}
# Longest spelling first: "mm" before "m", "°c" before "°".
_UNIT_PATTERN = "|".join(
    f"(?-i:{re.escape(s)})" if s in _EXACT_UNIT_OF else re.escape(s)
    for s in sorted([*_UNIT_OF, *_EXACT_UNIT_OF], key=len, reverse=True)
)
# Not followed by a letter: "3 macchine" is not "3 m", "2 sensori" is not "2 s";
# nor by an apostrophe: in "DX400 l'allarme" the "l" is an elided article
# (l', un', dell'), not litres.
_UNIT_AFTER = re.compile(rf"\s?({_UNIT_PATTERN})(?![^\W\d_]|['\u2019])", re.IGNORECASE)
# A number right after letters, with or without a hyphen, is a code (DX400,
# M10, MAN-400, F-133, PD-15040): never a measure, whatever follows it.
_CODE_BEFORE = re.compile(r"[^\W\d_]-?$")
_UNIT_WORD = re.compile(rf"(?<![^\W\d_])({_UNIT_PATTERN})(?![^\W\d_])", re.IGNORECASE)
_CURRENCY_BEFORE = re.compile(r"(€|eur|usd)\s?$", re.IGNORECASE)
# "pressa 3": a word, one space, the number.
_WORD_BEFORE = re.compile(r"(?<![^\W\d_])([^\W\d_]+) $")
_MEASURE = re.compile(
    rf"\d+(?:[.,]\d+)*\s?(?:{_UNIT_PATTERN})(?![^\W\d_]|['\u2019])", re.IGNORECASE
)

# "Coppia (Nm): 49" in an Excel row, "Coppia (Nm) = 49" in a table triplet.
_FIELD_SEPARATORS = re.compile(r"[\n·;|]")
_TABLE_RULE = re.compile(r"^\|?\s*:?-{3,}")
_LABEL_START = re.compile(r"[:=]|(?<=[.!?])\s")


def _unit(spelling: str) -> str:
    return _EXACT_UNIT_OF.get(spelling) or _UNIT_OF[spelling.lower()]


def units_in(text: str) -> set[str]:
    """The units named in a header or label, e.g. {"Nm"} for "Coppia (Nm)"."""
    return {_unit(m.group(1)) for m in _UNIT_WORD.finditer(text)}


@dataclass(frozen=True)
class _Number:
    value: str
    unit: str | None  # None: written without a unit
    code: bool = False  # glued to letters: DX400, M10, MAN-400
    word: str | None = None  # the word right before it, "pressa" in "pressa 3"


def _strip_inline_enumeration(text: str) -> str:
    """Remove "1) ... 2) ... 3)" step markers written inside a sentence.

    Only a run counting up from 1 is removed: a lone "49)" may be a value and
    must still be checked.
    """
    spans, expected = [], 1
    for match in _INLINE_ITEM.finditer(text):
        if int(match.group(1)) == expected:
            spans.append(match.span())
            expected += 1
    if len(spans) < 2:
        return text
    for start, end in reversed(spans):
        text = text[:start] + " " + text[end:]
    return text


def citation_numbers(text: str) -> set[int]:
    """Passage numbers cited inline, e.g. [2] or [1, 3]."""
    return {int(n) for marker in _CITATION.findall(text) for n in re.findall(r"\d+", marker)}


# Dots as thousands separators: one to three digits, not starting with 0, then
# groups of exactly three ("4.000", "1.234.567"). "2.5" and "0.125" are decimals.
_THOUSANDS = re.compile(r"[1-9]\d{0,2}(?:\.\d{3})+")


def number_value(raw: str) -> str:
    """The number as compared: "4.000" and "4000" are one value, so are "2,5",
    "2.5" and "2,50". A comma is a decimal comma, unless a dot comes after it
    ("1,234.5"); with both, the last one is the decimal separator."""
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):  # 1.234,5
            raw = raw.replace(".", "").replace(",", ".")
        else:  # 1,234.5
            raw = raw.replace(",", "")
    elif _THOUSANDS.fullmatch(raw):
        raw = raw.replace(".", "")
    else:
        raw = raw.replace(",", ".")
    try:
        value = Decimal(raw)
    except InvalidOperation:  # "1.2.3": a version, not a number; compared as written
        return raw
    return format(value.normalize(), "f")


def _numbers(text: str, generous: bool = False) -> list[_Number]:
    """Every number in `text` with its unit; citations and step markers left out.

    A number glued to letters before it is a code, without a unit. With
    `generous` (a source), it is also a value with the unit that follows:
    "per12mesi" gives both 12 and 12 months.
    """
    text = _LIST_MARKER.sub(" ", _CITATION.sub(" ", text))
    text = _strip_inline_enumeration(text)
    found = []
    for match in _NUMBER.finditer(text):
        if _CODE_BEFORE.search(text, max(0, match.start() - 2), match.start()):
            value = number_value(match.group())
            found.append(_Number(value, None, code=True))
            after = _UNIT_AFTER.match(text, match.end()) if generous else None
            if after:
                found.append(_Number(value, _unit(after.group(1))))
            continue
        after = _UNIT_AFTER.match(text, match.end())
        before = _CURRENCY_BEFORE.search(text, 0, match.start())
        unit = _unit(after.group(1)) if after else (_unit(before.group(1)) if before else None)
        word = _WORD_BEFORE.search(text, max(0, match.start() - 40), match.start())
        found.append(
            _Number(number_value(match.group()), unit, word=word.group(1).lower() if word else None)
        )
    return found


def numbers_in(text: str) -> set[str]:
    """Numeric values in `text`, as number_value() writes them."""
    return {n.value for n in _numbers(text)}


def measured_values_in(text: str) -> set[str]:
    """The numbers of `text` written with a unit: "50 Nm", "2,5 bar", "10 %"."""
    return {n.value for n in _numbers(text) if n.unit}


def _from_fields(text: str) -> list[tuple[str, str]]:
    """(value, unit) for numbers without a unit whose field label names one:
    "Coppia (Nm): 49" gives ("49", "Nm"). One entry per number."""
    found = []
    for field in _FIELD_SEPARATORS.split(text):
        label, separator, value = max(field.rpartition(":"), field.rpartition("="), key=len)
        # The label is what comes right before ":" or "=", not the sentence
        # before it: in "40 Nm. Giacenza: 40" the second 40 has no unit.
        label = _LABEL_START.split(label)[-1]
        # A measure in the label is a value, not the unit of the field: in
        # "oltre 60 °C: allarme 3033" the 3033 is not in °C.
        label = _MEASURE.sub(" ", label)
        units = units_in(label) if separator else set()
        for n in _numbers(value) if units else []:
            if n.unit is None:
                found += [(n.value, unit) for unit in sorted(units)][:1]
    return found


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _from_tables(text: str) -> list[tuple[str, str]]:
    """(value, unit) for numbers without a unit in a Markdown table column
    whose header names a unit: "| Coppia (Nm) |" over "| 49 |". One entry per
    number."""
    found = []
    lines = text.splitlines()
    for i in range(len(lines) - 1):
        if not (lines[i].lstrip().startswith("|") and _TABLE_RULE.match(lines[i + 1].strip())):
            continue
        header = [sorted(units_in(cell)) for cell in _cells(lines[i])]
        for row in lines[i + 2 :]:
            if not row.lstrip().startswith("|"):
                break
            for units, cell in zip(header, _cells(row), strict=False):
                if units:
                    found += [(n.value, units[0]) for n in _numbers(cell) if n.unit is None]
    return found


# A unit written once for two numbers of the same expression, in a source:
# "6 bar (min 5,5)", "5,5-6 bar", "da 5,5 a 6 bar", "tra 5,5 e 6 bar", "5,5/6 bar",
# "min 5,5 max 6 bar". The first number takes the unit of the second, or the
# number in brackets the unit of the measure before them.
_NUM = r"(?<![\d.,])\d+(?:[.,]\d+)*"
_IN_BRACKETS = re.compile(
    rf"{_NUM}\s?({_UNIT_PATTERN})\s*\(\s*(?:(?:min|max|minimo|massimo|circa|fino\s+a)\.?\s*)?"
    rf"({_NUM})\s*\)",
    re.IGNORECASE,
)
# "e" is a range only after "tra": "tra 4 e 6 bar" is one, "4 e 45 Nm" lists
# two values.
_RANGE = re.compile(
    rf"(?:\btra\s+({_NUM})\s+e\s+|({_NUM})\s*(?:[-\u2013\u2014/]|\s(?:a|max\.?|massimo)\s)\s*)"
    rf"{_NUM}\s?({_UNIT_PATTERN})(?![^\W\d_]|['\u2019])",
    re.IGNORECASE,
)


# The same in an answer, read strictly: only a range written as one
# expression, "5-7%", "5\u201310 minuti", "da 5 a 7 bar", "tra 4 e 6 bar". "e"
# without "tra" joins two values ("4 e 45 Nm"), and a unit from elsewhere in
# the sentence never counts.
_ANSWER_RANGE = re.compile(
    rf"(?:({_NUM})\s?[-\u2013\u2014]\s?|\bda\s+({_NUM})\s+a\s+|\btra\s+({_NUM})\s+e\s+)"
    rf"{_NUM}\s?({_UNIT_PATTERN})(?![^\W\d_]|['\u2019])",
    re.IGNORECASE,
)


def _answer_numbers(answer: str) -> list[_Number]:
    """The numbers of an answer; the first number of a range written as one
    expression takes the range's unit."""
    shared = Counter(
        (number_value(next(g for g in m.groups()[:3] if g)), _unit(m.group(4)))
        for m in _ANSWER_RANGE.finditer(_CITATION.sub(" ", answer))
    )
    found = []
    for n in _numbers(answer):
        unit = next((u for (v, u), k in shared.items() if v == n.value and k > 0), None)
        if n.unit is None and not n.code and unit:
            shared[(n.value, unit)] -= 1
            n = _Number(n.value, unit)
        found.append(n)
    return found


def _from_expressions(text: str) -> list[tuple[str, str]]:
    """(value, unit) for numbers without a unit that share the unit of the
    measure in the same expression. One entry per number."""
    found = [(number_value(m.group(2)), _unit(m.group(1))) for m in _IN_BRACKETS.finditer(text)]
    found += [
        (number_value(m.group(1) or m.group(2)), _unit(m.group(3))) for m in _RANGE.finditer(text)
    ]
    return found


# In the question and the source labels, the numbers that name something
# rather than measure it: pages, revisions, dates. "p. 12-14", "rev. 3",
# "2026-03-01", "1 marzo 2026", "01/03/2026", "2024".
_MONTH_NAMES = (
    "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre"
    "|dicembre|january|february|march|april|may|june|july|august|september|october"
    "|november|december"
)
_REFERENCES = re.compile(
    r"\b(?:p|pp|pag|pagg|pagina|pagine|page|pages|rev|revisione|revision)\.?\s?"
    r"\d+(?:\s?[-\u2013]\s?\d+)?"
    r"|\b\d{4}-\d{2}-\d{2}\b"
    r"|\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b"
    rf"|\b(?:\d{{1,2}}\s+)?(?:{_MONTH_NAMES})\s+\d{{4}}\b"
    r"|\b(?:19|20)\d{2}\b",
    re.IGNORECASE,
)
# Words that introduce a value, not a name: "a 45", "di 3", "tra 4".
_NOT_NAMES = frozenset(
    "a ad al alla da dal dalla di del della e ed o in nel nella con su sul sulla per tra fra"
    " fino circa oltre sotto sopra almeno max min massimo minimo ogni è sono "
    "at to of and or in on for from by with up about over under than is are".split()
)


def _identifiers(text: str) -> tuple[set[str], set[tuple[str, str]]]:
    """Numbers of the question or a source label that name something: codes,
    pages, revisions and dates as values; other numbers without a unit as
    (word before, value), "pressa 3" as ("pressa", "3")."""
    values = {n.value for n in _numbers(text) if n.code}
    for match in _REFERENCES.finditer(text):
        values |= {number_value(m.group()) for m in _NUMBER.finditer(match.group())}
        values |= {match.group()}  # "01.03.2026" as one value
    named = {
        (n.word, n.value)
        for n in _numbers(text)
        if n.unit is None and not n.code and n.word and n.word not in _NOT_NAMES
    }
    return values, named


@dataclass
class _Support:
    """What the cited passages back."""

    with_unit: set[tuple[str, str]]  # (value, unit): written next to it, or named by header/label
    without_unit: set[str]  # values written with no unit and under no header or label naming one
    anywhere: set[str]  # every value, in any form


def _support(sources: Iterable[str]) -> _Support:
    support = _Support(set(), set(), set())
    for source in sources:
        numbers = _numbers(source, generous=True)
        labelled = _from_fields(source) + _from_tables(source) + _from_expressions(source)
        support.with_unit |= {(n.value, n.unit) for n in numbers if n.unit} | set(labelled)
        support.anywhere |= {n.value for n in numbers}
        # A number counts as written without a unit only if some occurrence
        # of it has none of its own and no header or label gives it one.
        bare = Counter(n.value for n in numbers if n.unit is None)
        bare.subtract(Counter(value for value, _ in labelled))
        support.without_unit |= {value for value, count in bare.items() if count > 0}
    return support


def unsupported_numbers(
    answer: str, sources: Iterable[str], context: Iterable[str] = (), strict: bool = False
) -> list[str]:
    """Numbers in the answer that the sources do not support.

    `sources` (the text of the cited passages) back a number with a unit
    with the same unit (written next to it, or in its table header or field
    label), and a number without a unit only where they write it without a
    unit or as a code: never where it is only a measure. Pieces and currencies
    (UNITS_BACKED_BY_NUMBER) are also backed by the number written without a
    unit ("Giacenza Sede: 4" backs "4 pezzi"), never by the number with
    another unit only; `strict=True` leaves this exception out, to see when
    it was needed. `context` (the question, the source labels) backs only
    numbers the answer writes without a unit, and only where it names
    something: a code, a page, a revision, a date, or the same word and
    number in the answer ("pressa 3").
    """
    support = _support(sources)
    context_values: set[str] = set()
    context_named: set[tuple[str, str]] = set()
    for text in context:
        values, named = _identifiers(text)
        context_values |= values
        context_named |= named

    def backed(n: _Number) -> bool:
        if n.unit is None:
            return (
                n.value in support.without_unit
                or n.value in context_values
                or (n.word, n.value) in context_named
            )
        if (n.value, n.unit) in support.with_unit:
            return True
        return not strict and n.unit in UNITS_BACKED_BY_NUMBER and n.value in support.without_unit

    return sorted({n.value for n in _answer_numbers(answer) if not backed(n)})

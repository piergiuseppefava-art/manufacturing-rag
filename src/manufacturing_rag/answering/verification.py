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
# written (see unsupported_numbers). Numbers without a unit, such as the
# machine of the question ("pressa 3", "M10") or the page in a source label,
# may also come from the question or the labels; a value may not: "Confermi
# 50 Nm?" must not confirm itself, nor borrow the 50 of "p. 50".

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
            found.append(_Number(value, None))
            after = _UNIT_AFTER.match(text, match.end()) if generous else None
            if after:
                found.append(_Number(value, _unit(after.group(1))))
            continue
        after = _UNIT_AFTER.match(text, match.end())
        before = _CURRENCY_BEFORE.search(text, 0, match.start())
        unit = _unit(after.group(1)) if after else (_unit(before.group(1)) if before else None)
        found.append(_Number(number_value(match.group()), unit))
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
# "6 bar (min 5,5)", "5,5-6 bar", "da 5,5 a 6 bar", "5,5/6 bar",
# "min 5,5 max 6 bar". The first number takes the unit of the second, or the
# number in brackets the unit of the measure before them.
_NUM = r"(?<![\d.,])\d+(?:[.,]\d+)*"
_IN_BRACKETS = re.compile(
    rf"{_NUM}\s?({_UNIT_PATTERN})\s*\(\s*(?:(?:min|max|minimo|massimo|circa|fino\s+a)\.?\s*)?"
    rf"({_NUM})\s*\)",
    re.IGNORECASE,
)
_RANGE = re.compile(
    rf"({_NUM})\s*(?:[-\u2013\u2014/]|\s(?:a|e|max\.?|massimo)\s)\s*{_NUM}\s?({_UNIT_PATTERN})"
    r"(?![^\W\d_]|['\u2019])",
    re.IGNORECASE,
)


def _from_expressions(text: str) -> list[tuple[str, str]]:
    """(value, unit) for numbers without a unit that share the unit of the
    measure in the same expression. One entry per number."""
    found = [(number_value(m.group(2)), _unit(m.group(1))) for m in _IN_BRACKETS.finditer(text)]
    found += [(number_value(m.group(1)), _unit(m.group(2))) for m in _RANGE.finditer(text)]
    return found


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
    label), and a number without a unit in any form. Pieces and currencies
    (UNITS_BACKED_BY_NUMBER) are also backed by the number written without a
    unit ("Giacenza Sede: 4" backs "4 pezzi"), never by the number with
    another unit only; `strict=True` leaves this exception out, to see when
    it was needed. `context` (the question, the source labels) backs only
    numbers the answer writes without a unit: a model, a page, a revision,
    a date.
    """
    support = _support(sources)
    in_context: set[str] = set()
    for text in context:
        in_context |= numbers_in(text)

    def backed(n: _Number) -> bool:
        if n.unit is None:
            return n.value in support.anywhere | in_context
        if (n.value, n.unit) in support.with_unit:
            return True
        return not strict and n.unit in UNITS_BACKED_BY_NUMBER and n.value in support.without_unit

    return sorted({n.value for n in _numbers(answer) if not backed(n)})

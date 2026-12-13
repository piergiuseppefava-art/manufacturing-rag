# Answer Verification
# Deterministic checks on every generated answer, before a user sees it.
# A torque, pressure or interval that does not appear in the cited passages
# is treated as invented: the answer is withheld.
#
# A measured value (a number with its unit: "50 Nm", "6 bar", "4.000 ore")
# must be in the text of a cited passage with the same unit: "45 bar" is not
# backed by "45 Nm". In a table the unit may stand in the column header
# ("| Coppia (Nm) |" over "| 49 |") or in the label of an Excel row
# ("Coppia (Nm): 49"). Numbers without a unit, such as the machine of the
# question ("pressa 3", "M10") or the page in a source label, may also come
# from the question or the labels; a value may not: "Confermi 50 Nm?" must
# not confirm itself, nor borrow the 50 of "p. 50".

import re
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

_UNIT_OF = {s: unit for unit, spellings in _UNIT_SPELLINGS.items() for s in spellings}
_EXACT_UNIT_OF = {s: unit for unit, spellings in _CASE_SENSITIVE_UNITS.items() for s in spellings}
# Longest spelling first: "mm" before "m", "°c" before "°".
_UNIT_PATTERN = "|".join(
    f"(?-i:{re.escape(s)})" if s in _EXACT_UNIT_OF else re.escape(s)
    for s in sorted([*_UNIT_OF, *_EXACT_UNIT_OF], key=len, reverse=True)
)
# Not followed by a letter: "3 macchine" is not "3 m", "2 sensori" is not "2 s".
_UNIT_AFTER = re.compile(rf"\s?({_UNIT_PATTERN})(?![^\W\d_])", re.IGNORECASE)
_UNIT_WORD = re.compile(rf"(?<![^\W\d_])({_UNIT_PATTERN})(?![^\W\d_])", re.IGNORECASE)
_CURRENCY_BEFORE = re.compile(r"(€|eur|usd)\s?$", re.IGNORECASE)

# "Coppia (Nm): 49" in an Excel row, "Coppia (Nm) = 49" in a table triplet.
_FIELD_SEPARATORS = re.compile(r"[\n·;|]")
_TABLE_RULE = re.compile(r"^\|?\s*:?-{3,}")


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


def _numbers(text: str) -> list[_Number]:
    """Every number in `text` with its unit; citations and step markers left out."""
    text = _LIST_MARKER.sub(" ", _CITATION.sub(" ", text))
    text = _strip_inline_enumeration(text)
    found = []
    for match in _NUMBER.finditer(text):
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


def _from_fields(text: str) -> set[tuple[str, str]]:
    """(value, unit) for numbers without a unit whose field label names one:
    "Coppia (Nm): 49" gives ("49", "Nm")."""
    found = set()
    for field in _FIELD_SEPARATORS.split(text):
        label, separator, value = max(field.rpartition(":"), field.rpartition("="), key=len)
        if not separator:
            continue
        for unit in units_in(label):
            found |= {(n.value, unit) for n in _numbers(value) if n.unit is None}
    return found


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _from_tables(text: str) -> set[tuple[str, str]]:
    """(value, unit) for numbers without a unit in a Markdown table column
    whose header names a unit: "| Coppia (Nm) |" over "| 49 |"."""
    found = set()
    lines = text.splitlines()
    for i in range(len(lines) - 1):
        if not (lines[i].lstrip().startswith("|") and _TABLE_RULE.match(lines[i + 1].strip())):
            continue
        header = [units_in(cell) for cell in _cells(lines[i])]
        for row in lines[i + 2 :]:
            if not row.lstrip().startswith("|"):
                break
            for units, cell in zip(header, _cells(row), strict=False):
                for unit in units:
                    found |= {(n.value, unit) for n in _numbers(cell) if n.unit is None}
    return found


def _supported_values(source: str) -> set[tuple[str, str | None]]:
    """What a passage backs: each number with the unit written next to it,
    or named by its table header or field label."""
    return (
        {(n.value, n.unit) for n in _numbers(source)} | _from_fields(source) | _from_tables(source)
    )


def unsupported_numbers(
    answer: str, sources: Iterable[str], context: Iterable[str] = ()
) -> list[str]:
    """Numbers in the answer that the sources do not support.

    `sources` (the text of the cited passages) back a number with a unit only
    with the same unit (written next to it, or in its table header or field
    label), and a number without a unit in any form. `context` (the question,
    the source labels) backs only numbers the answer writes without a unit:
    a model, a page, a revision, a date.
    """
    backed: set[tuple[str, str | None]] = set()
    for source in sources:
        backed |= _supported_values(source)
    any_unit = {value for value, _ in backed}
    in_context: set[str] = set()
    for text in context:
        in_context |= numbers_in(text)
    unsupported = {
        n.value
        for n in _numbers(answer)
        if ((n.value, n.unit) not in backed if n.unit else n.value not in any_unit | in_context)
    }
    return sorted(unsupported)

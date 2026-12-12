# Answer Verification
# Deterministic checks on every generated answer, before a user sees it.
# A torque, pressure or interval that does not appear in the cited passages
# is treated as invented: the answer is withheld.
#
# A measured value (a number with its unit: "50 Nm", "6 bar", "4.000 ore")
# must be in the text of a cited passage. Other numbers, such as the machine
# of the question ("pressa 3", "M10") or the page in a source label, may also
# come from the question or the labels; a value may not: "Confermi 50 Nm?"
# must not confirm itself, nor borrow the 50 of "p. 50".

import re
from collections.abc import Iterable

_CITATION = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")
_LIST_MARKER = re.compile(r"^\s*\d+[.)]\s", re.MULTILINE)  # "1. Stop the press"
_INLINE_ITEM = re.compile(r"(?<![\w.,])(\d{1,2})[.)](?=\s)")  # "...: 1) stop 2) lock"
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

# Units after a number that make it a measured value. Not followed by a
# letter: "3 macchine" is not "3 m", "2 sensori" is not "2 s". Amperes are
# left out: "da 2 a 4" is Italian, not a current.
_UNITS = (
    "n·m|nm|kn|n|mbar|bar|mpa|kpa|pa|psi|°c|°f|°|"
    "µm|um|mm²|mm2|mm|cm|km|m|ml|lt|litri|litro|litres|liters|l|kg|g|t|"
    "rpm|giri|khz|hz|kva|kw|w|vac|vdc|v|nl/min|l/min|m³/h|m3/h|"
    "ore|ora|h|minuti|minuto|min|secondi|secondo|sec|s|giorni|giorno|gg|"
    "settimane|settimana|mesi|mese|anni|anno|"
    "hours|hour|minutes|seconds|days|weeks|months|years|"
    "cicli|cycles|pezzi|pz|pcs|pieces|unità|units|euro|eur|usd|€|%"
)
_UNIT_AFTER = re.compile(rf"\s?(?:{_UNITS})(?![^\W\d_])", re.IGNORECASE)
_CURRENCY_BEFORE = re.compile(r"(?:€|eur|usd)\s?$", re.IGNORECASE)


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


def _numbers(text: str) -> list[tuple[str, bool]]:
    """(number, is a measured value) for every number in `text`, decimal
    comma normalised to a dot; citations and step markers left out."""
    text = _LIST_MARKER.sub(" ", _CITATION.sub(" ", text))
    text = _strip_inline_enumeration(text)
    found = []
    for match in _NUMBER.finditer(text):
        measured = bool(
            _UNIT_AFTER.match(text, match.end()) or _CURRENCY_BEFORE.search(text, 0, match.start())
        )
        found.append((match.group().replace(",", "."), measured))
    return found


def numbers_in(text: str) -> set[str]:
    """Numeric values in `text`, decimal comma normalised to a dot."""
    return {number for number, _ in _numbers(text)}


def measured_values_in(text: str) -> set[str]:
    """The numbers of `text` written with a unit: "50 Nm", "2,5 bar", "10 %"."""
    return {number for number, measured in _numbers(text) if measured}


def unsupported_numbers(
    answer: str, sources: Iterable[str], context: Iterable[str] = ()
) -> list[str]:
    """Numbers in the answer that the sources do not support.

    `sources` (the text of the cited passages) support any number.
    `context` (the question, the source labels) supports only numbers the
    answer writes without a unit: a model, a page, a revision, a date.
    """
    in_sources: set[str] = set()
    for source in sources:
        in_sources |= numbers_in(source)
    in_context: set[str] = set()
    for text in context:
        in_context |= numbers_in(text)
    unsupported = {
        number
        for number, measured in _numbers(answer)
        if number not in in_sources and (measured or number not in in_context)
    }
    return sorted(unsupported)

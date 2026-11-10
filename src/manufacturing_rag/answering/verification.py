# Answer Verification
# Deterministic checks on every generated answer, before a user sees it.
# A torque, pressure or interval that does not appear in the cited passages
# is treated as invented: the answer is withheld.

import re
from collections.abc import Iterable

_CITATION = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")
_LIST_MARKER = re.compile(r"^\s*\d+[.)]\s", re.MULTILINE)  # "1. Stop the press"
_INLINE_ITEM = re.compile(r"(?<![\w.,])(\d{1,2})[.)](?=\s)")  # "...: 1) stop 2) lock"
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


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


def numbers_in(text: str) -> set[str]:
    """Numeric values in `text`, decimal comma normalised to a dot."""
    text = _LIST_MARKER.sub(" ", _CITATION.sub(" ", text))
    text = _strip_inline_enumeration(text)
    return {n.replace(",", ".") for n in _NUMBER.findall(text)}


def unsupported_numbers(answer: str, sources: Iterable[str]) -> list[str]:
    """Numbers in the answer that appear in none of the sources."""
    supported: set[str] = set()
    for source in sources:
        supported |= numbers_in(source)
    return sorted(numbers_in(answer) - supported)

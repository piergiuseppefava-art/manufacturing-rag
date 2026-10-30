# Answer Verification
# Deterministic checks on every generated answer, before a user sees it.
# A torque, pressure or interval that does not appear in the cited passages
# is treated as invented: the answer is withheld.

import re
from typing import Iterable

_CITATION = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")
_LIST_MARKER = re.compile(r"^\s*\d+[.)]\s", re.MULTILINE)  # "1. Stop the press"
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def citation_numbers(text: str) -> set[int]:
    """Passage numbers cited inline, e.g. [2] or [1, 3]."""
    return {int(n) for marker in _CITATION.findall(text) for n in re.findall(r"\d+", marker)}


def numbers_in(text: str) -> set[str]:
    """Numeric values in `text`, decimal comma normalised to a dot."""
    text = _LIST_MARKER.sub(" ", _CITATION.sub(" ", text))
    return {n.replace(",", ".") for n in _NUMBER.findall(text)}


def unsupported_numbers(answer: str, sources: Iterable[str]) -> list[str]:
    """Numbers in the answer that appear in none of the sources."""
    supported: set[str] = set()
    for source in sources:
        supported |= numbers_in(source)
    return sorted(numbers_in(answer) - supported)

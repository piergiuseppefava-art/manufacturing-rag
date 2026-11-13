# Credentials in Documents
# A password written in a manual is given to anyone allowed to read that
# manual. Ingestion flags such documents so an administrator can remove the
# secret at the source; answers are not blocked.

import re
from collections.abc import Sequence

from manufacturing_rag.ingestion.parsing import Chunk

_PATTERNS = [
    re.compile(
        r"\b(?:password|passwd|pwd|parola\s+chiave|chiave\s+di\s+accesso|pin)\b\s*[:=]\s*\S{3,}",
        re.IGNORECASE,
    ),
    re.compile(r"\bapi[_\s-]?key\b\s*[:=]\s*\S{8,}", re.IGNORECASE),
    re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
    re.compile(r"\b(?:sk|pk)-[A-Za-z0-9_-]{20,}\b"),  # common API key format
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),  # AWS access key
]


def credential_locations(chunks: Sequence[Chunk]) -> list[str]:
    """Where chunks seem to contain a secret: 'p. 4', a section, or a chunk number."""
    return matching_locations(chunks, _PATTERNS)


def matching_locations(chunks: Sequence[Chunk], patterns: Sequence[re.Pattern]) -> list[str]:
    """Where chunks match one of the patterns: 'p. 4', a section, or a chunk number."""
    locations = []
    for index, chunk in enumerate(chunks):
        if any(pattern.search(chunk.content) for pattern in patterns):
            if chunk.page_start is not None:
                location = f"p. {chunk.page_start}"
            else:
                location = chunk.section or f"chunk {index + 1}"
            if location not in locations:
                locations.append(location)
    return locations

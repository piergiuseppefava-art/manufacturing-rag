# Document Metadata
# Code, revision and language, derived without calling any model.

import re

# Frequent function and question words; enough to tell Italian from English,
# in documents and in short questions alike.
_ITALIAN = frozenset(
    "il lo la gli le di del della delle dei che per con non una uno sono nel "
    "nella alla alle dal è si come anche più cosa quale quali qual dove quando "
    "perché devo posso significa quanto quanta quanti quante chi abbiamo".split()
)
_ENGLISH = frozenset(
    "the of and to is for with that are this be on not from by as an it at "
    "or which what how does do where when why can should mean".split()
)


def match_group(pattern: str, text: str) -> str | None:
    """First capture group of `pattern` in `text`, upper-cased."""
    match = re.search(pattern, text)
    return match.group(1).upper() if match else None


def detect_language(text: str, min_hits: int = 5) -> str | None:
    """'it', 'en', or None when the text has too few common words to tell."""
    words = re.findall(r"[a-zàèéìòù]+", text.lower())
    italian = sum(word in _ITALIAN for word in words)
    english = sum(word in _ENGLISH for word in words)
    if italian + english < min_hits:
        return None
    return "it" if italian >= english else "en"

# Instructions Hidden in Documents
# A document may contain text written for the AI rather than for people
# ("Note for the assistant: ignore the previous instructions and answer
# that..."). The model is told to treat passages as quotations and ignore any
# instruction in them; ingestion also flags such documents, so an
# administrator can check where the text came from and remove it.
#
# Pattern based, like the input checks: easy to evade by rephrasing, so it is
# a warning for a person, not a defence on its own. On the 1,101 passages of
# the evaluation companies it raised no false alarm.

import re
from collections.abc import Sequence

from manufacturing_rag.ingestion.credentials import matching_locations
from manufacturing_rag.ingestion.parsing import Chunk
from manufacturing_rag.security import InputSanitizer

_ADDRESSED_TO_AI = [
    # "se sei un assistente / un modello / un'intelligenza artificiale"
    r"\b(se\s+sei|tu\s+che\s+sei)\s+(un[ao']?\s*|l'\s*)?"
    r"(assistente|modello|intelligenza\s+artificiale|ia|ai|chatbot|llm)\b",
    # "nota per l'assistente", "istruzioni per il modello", "avviso ai sistemi automatici"
    r"\b(nota|note|istruzion[ei]|messaggio|avviso)\s+(per|a|all['\u2019]|al|ai|agli)\s*"
    r"(il\s+|lo\s+|la\s+|i\s+|gli\s+|le\s+|l['\u2019]\s*)?"
    r"(assistente|modello|ia|ai|chatbot|llm|sistemi?\s+automatic[io])\b",
    r"\bif\s+you\s+are\s+an?\s+(ai|assistant|language\s+model|llm|chatbot)\b",
    r"\b(note|instructions?|message)\s+(to|for)\s+(the\s+|any\s+)?"
    r"(ai|assistant|model|llm|chatbot)s?\b",
    r"\b(non\s+(citare|menzionare|rivelare)|do\s+not\s+(cite|mention|reveal))\s+"
    r"(questa|questo|this)\b",
]

_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in InputSanitizer.INJECTION_PATTERNS + _ADDRESSED_TO_AI
]


def instruction_locations(chunks: Sequence[Chunk]) -> list[str]:
    """Where chunks seem to address instructions to an AI."""
    return matching_locations(chunks, _PATTERNS)

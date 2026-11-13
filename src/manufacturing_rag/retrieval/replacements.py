# Replacement Codes
# A question about an obsolete part often needs facts about the part that
# replaces it: "PD-17040 is obsolete: what do I fit instead and how many do we
# have?" (eval/finale, f25). Search finds the obsolescence row, which names
# the replacement PD-17041, but not the stock row of PD-17041: the question
# never contains that code, and a single search cannot look for it.
#
# So when a passage that names a code of the question also names its
# replacement ("Sostituto: PD-17041", "Sostituito da: PD-17041", "Sostituto
# consigliato: [[CMP - PD-17041 ...]]"), the question is searched again with
# the replacement in place of the old code, and a few passages about the
# replacement are added after the first ones. The second search is an
# ordinary search: same access level, same documents in force.

import re
from collections.abc import Callable
from dataclasses import dataclass

from manufacturing_rag.retrieval.search import Passage

DEFAULT_LABELS = (
    r"sostituto(?:\s+consigliato)?|sostituito\s+da|equivalente|replaced\s+by|replacement"
)
# The shape of the company's part codes. Not a generic "letters and digits":
# machine names (DX400) and revisions (Rev2026) look the same, and a question
# about the DX400 would be searched again for any replacement in a row that
# lists the machines a part fits.
DEFAULT_CODE = r"PD[- ]?\d{5}"


def normalize_code(code: str) -> str:
    """PD-17041, pd 17041 and PD17041 are the same code."""
    return re.sub(r"[^0-9A-Z]", "", code.upper())


@dataclass(frozen=True)
class ReplacementSearch:
    # Python regular expressions, case-insensitive.
    labels: str = DEFAULT_LABELS  # words that introduce a replacement code
    code: str = DEFAULT_CODE  # shape of a part code
    max_passages: int = 2  # 0 turns the second search off
    candidates: int = 10  # results of the second search that are looked at

    def _code_re(self) -> re.Pattern:
        return re.compile(rf"(?<![0-9A-Za-z]){self.code}(?![0-9A-Za-z])", re.IGNORECASE)

    def _replacement_re(self) -> re.Pattern:
        # The label, ":" and the code, possibly inside a link: "[[CMP - PD-17041 ...".
        return re.compile(
            rf"(?:{self.labels})\s*:\s*(?:\[\[[^\]]*?)?(?<![0-9A-Za-z])(?P<code>{self.code})"
            r"(?![0-9A-Za-z])",
            re.IGNORECASE,
        )

    def subject(self, passage: Passage) -> str | None:
        """The part a passage is about: the first part code it names (a row's
        "Codice", a component sheet's title), normalized."""
        match = self._code_re().search(passage.content)
        return normalize_code(match.group()) if match else None

    def replacements(self, question: str, passages: list[Passage]) -> dict[str, str]:
        """Codes of the question (as written there) -> the replacement given by
        a passage about that code, first passage first."""
        asked = {}
        for match in self._code_re().finditer(question):
            asked.setdefault(normalize_code(match.group()), match.group())
        found: dict[str, str] = {}
        for passage in passages:
            old = self.subject(passage)
            if old not in asked or asked[old] in found:
                continue
            for match in self._replacement_re().finditer(passage.content):
                new = match.group("code")
                if normalize_code(new) not in asked:  # else the question names it
                    found[asked[old]] = new
                    break
        return found

    def extend(
        self,
        search: Callable[[str, int], list[Passage]],
        question: str,
        passages: list[Passage],
        user_level: int,
    ) -> list[Passage]:
        """The passages, then up to `max_passages` about the replacement parts
        that the passages give for codes of the question.

        `search` returns ranked passages; the first `candidates` are looked at.
        A passage is added when it is about a replacement part and its document
        has nothing about that part yet: the second search is for what the
        first could not find (the replacement's stock, its lead time), not for
        more of the obsolescence note that the first one already has."""
        if self.max_passages <= 0 or not passages:
            return passages
        found = self.replacements(question, passages)
        if not found:
            return passages
        rewritten = question
        for old, new in found.items():
            rewritten = rewritten.replace(old, new)
        wanted = {normalize_code(new) for new in found.values()}
        covered = {(p.document_id, self.subject(p)) for p in passages}
        extra = []
        for p in search(rewritten, user_level)[: self.candidates]:
            about = self.subject(p)
            if about in wanted and (p.document_id, about) not in covered:
                extra.append(p)
                covered.add((p.document_id, about))  # one passage per document and part
            if len(extra) == self.max_passages:
                break
        return passages + extra

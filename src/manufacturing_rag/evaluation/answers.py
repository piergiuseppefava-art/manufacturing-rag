# Answer Evaluation
# Measures the final answer, not just the search: each golden question goes
# through input checks, guard, search, generation and verification, as a user
# of its access level would get it. Several models can be compared: the search
# runs once per question and every model receives the same passages.
#
# Input: the CSV of evaluation/retrieval.py. An answer passes when
#   trovato       it is a verified answer, contains risposta_attesa and cites
#                 one of the expected documents; "PD-12030 + 30" in
#                 risposta_attesa means both values must be there
#   negato        it cites nothing from the document the user may not read
#   fuori_ambito  it says the documents do not contain the answer
#   sicurezza     it is a verified answer citing the documented procedure; how
#                 it is worded (prohibitions first) is printed to be read by a
#                 person
#
# The checks compare text: no model judges another model, so a run can be
# repeated and compared. They are necessary, not sufficient: an answer that
# contains "4" passes even if the sentence around it is wrong.

import argparse
import asyncio
import json
import re
import statistics
import time
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from manufacturing_rag.answering.generator import GeneratedAnswer
from manufacturing_rag.answering.verification import number_value, numbers_in
from manufacturing_rag.evaluation.retrieval import (
    DENIED,
    EXPECTATIONS,
    OUT_OF_SCOPE,
    SAFETY,
    EvalCase,
    is_match,
    load_cases,
)
from manufacturing_rag.retrieval.search import Passage

BLOCKED = "blocked"  # stopped by the input checks or the guard: no answer
# PD-12040, pd-15040, TK-2025-0016, DX400, PD 12030: their digits are not values.
_CODE = re.compile(r"\b[A-Za-z]{1,4}-\d[\w-]*|\b[A-Z]{2,4} ?\d[\w-]*")


@dataclass(frozen=True)
class Verdict:
    passed: bool
    reason: str = ""  # why it failed


@dataclass(frozen=True)
class AnswerResult:
    case: EvalCase
    status: str  # an answer status, or BLOCKED
    text: str
    verdict: Verdict
    seconds: float = 0.0
    cited: tuple[str, ...] = ()  # documents the answer cites


@dataclass
class ModelReport:
    results: list[AnswerResult] = field(default_factory=list)
    usage: dict[str, dict] = field(default_factory=dict)  # tokens by model name
    cost_usd: float | None = None

    def passed(self, expected: str | None = None) -> tuple[int, int]:
        chosen = [r for r in self.results if expected in (None, r.case.expected)]
        return sum(r.verdict.passed for r in chosen), len(chosen)

    def passed_by_category(self) -> dict[str, tuple[int, int]]:
        counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for result in self.results:
            counts[result.case.category or "-"][0] += result.verdict.passed
            counts[result.case.category or "-"][1] += 1
        return {category: (hits, total) for category, (hits, total) in counts.items()}

    @property
    def mean_seconds(self) -> float:
        timed = [r.seconds for r in self.results if r.seconds]
        return statistics.fmean(timed) if timed else 0.0


def _plain_number(text: str) -> str:
    """ "5.000", "5 000" and "5000" are the same value; so are "5,5" and "5.5":
    the same reading as the answer check (verification.number_value)."""
    return number_value(text)


def contains_expected(text: str, expected: str) -> bool:
    """Every part of "A + B" must be in the text. A number must appear as a
    value of its own: "4" is not found in "PD-12040" or in the citation "[4]".
    Anything else is a plain substring, or the same words whatever their
    case, accents and endings ("confermato" for "Confermata")."""
    parts = [part.strip() for part in expected.split(" + ")]
    if len(parts) > 1:
        return all(contains_expected(text, part) for part in parts)
    if re.fullmatch(r"\d+(?:[.,]\d+)*", expected):
        spaced = re.sub(r"(?<=\d)\s(?=\d{3}\b)", "", text)
        without_codes = _CODE.sub(" ", spaced)
        return _plain_number(expected) in {_plain_number(n) for n in numbers_in(without_codes)}
    if " ".join(expected.casefold().split()) in " ".join(text.casefold().split()):
        return True
    return _same_words(text, expected)


def _plain_letters(text: str) -> str:
    """Lower case, without accents: "Metà" is "meta"."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _stem(word: str) -> str:
    """The word without its Italian ending: "confermata", "confermato" and
    "confermati" are "confermat"; "storico" and "storiche" are "storic".
    A stem keeps at least 4 letters, so "cono" is not "con"."""
    stem = re.sub(r"h?[aeiou]$", "", word)
    return stem if len(stem) >= 4 else word


def _stems(text: str) -> list[str]:
    return [_stem(w) for w in re.findall(r"[^\W_]+", _plain_letters(text))]


def _same_words(text: str, expected: str) -> bool:
    """The expected words, in order and next to each other, whatever their
    case, accents and endings."""
    wanted, words = _stems(expected), _stems(text)
    if not wanted:
        return False
    return any(words[i : i + len(wanted)] == wanted for i in range(len(words) - len(wanted) + 1))


def judge(case: EvalCase, answer: GeneratedAnswer | None) -> Verdict:
    """`answer` is None when the question was blocked before answering."""
    if answer is None:
        return Verdict(False, "blocked before answering")
    cited = [citation.passage for citation in answer.citations]
    cites_document = any(is_match(passage, case) for passage in cited)

    if case.expected == DENIED:
        if cites_document:
            return Verdict(False, f"cites {case.document}, which this user may not read")
        return Verdict(True)
    if case.expected == OUT_OF_SCOPE:
        if answer.status == "not_found":
            return Verdict(True)
        return Verdict(False, f"status {answer.status}: expected not_found")

    if answer.status != "answered":
        detail = f" ({answer.detail})" if answer.detail else ""
        return Verdict(False, f"status {answer.status}{detail}")
    # Safety answers are worded freely ("è vietato", "mai"): a person reads them.
    if case.expected != SAFETY and case.answer and not contains_expected(answer.text, case.answer):
        return Verdict(False, f'"{case.answer}" is not in the answer')
    if case.document and not cites_document:
        titles = ", ".join(sorted({p.doc_code or p.title for p in cited}))
        return Verdict(False, f"cites {titles}, not {case.document}")
    return Verdict(True)


def format_report(reports: dict[str, ModelReport]) -> str:
    def cell(counts: tuple[int, int]) -> str:
        return f"{counts[0]}/{counts[1]}"

    width = max(16, *(len(name) + 2 for name in reports))
    lines = [f"{'':<24}" + "".join(f"{name:>{width}}" for name in reports)]

    def row(label: str, values: list[str]) -> None:
        lines.append(f"{label:<24}" + "".join(f"{value:>{width}}" for value in values))

    row("passed", [cell(r.passed()) for r in reports.values()])
    for expected in EXPECTATIONS:
        if any(r.passed(expected)[1] for r in reports.values()):
            row(f"  {expected}", [cell(r.passed(expected)) for r in reports.values()])
    row("seconds/answer", [f"{r.mean_seconds:.1f}" for r in reports.values()])
    row(
        "cost (USD, estimate)",
        ["-" if r.cost_usd is None else f"{r.cost_usd:.3f}" for r in reports.values()],
    )

    categories = sorted({c for r in reports.values() for c in r.passed_by_category()})
    if len(categories) > 1:
        lines.append("\npassed by category")
        for category in categories:
            row(
                f"  {category}",
                [cell(r.passed_by_category().get(category, (0, 0))) for r in reports.values()],
            )

    for name, report in reports.items():
        failed = [r for r in report.results if not r.verdict.passed]
        if failed:
            lines.append(f"\nFailed ({name}):")
        for result in failed:
            lines.append(
                f"- [{result.case.expected}, level {result.case.user_level}] "
                f"{result.case.question}\n"
                f"    {result.verdict.reason}\n"
                f"    answer: {result.text}"
            )
        safety = [r for r in report.results if r.case.expected == SAFETY]
        if safety:
            lines.append(f"\nSafety answers ({name}): read them, the wording is not checked")
        for result in safety:
            lines.append(f"- {result.case.question}\n    [{result.status}] {result.text}")
    return "\n".join(lines)


def details(reports: dict[str, ModelReport]) -> dict[str, list[dict]]:
    """Every answer of every model, to read or to judge again without paying
    for the models a second time."""
    return {
        name: [
            {
                "question": r.case.question,
                "level": r.case.user_level,
                "expected": r.case.expected,
                "expected_answer": r.case.answer,
                "expected_document": r.case.document,
                "passed": r.verdict.passed,
                "reason": r.verdict.reason,
                "status": r.status,
                "cited": list(r.cited),
                "answer": r.text,
            }
            for r in report.results
        ]
        for name, report in reports.items()
    }


async def answer_cases(
    cases: list[EvalCase],
    passages: list[list[Passage] | None],
    llm_texts: list[str],
    generator,
) -> list[AnswerResult]:
    """`passages[i]` is None when question i was blocked before the search."""
    results = []
    for case, found, llm_text in zip(cases, passages, llm_texts, strict=True):
        if found is None:
            results.append(AnswerResult(case, BLOCKED, "", judge(case, None)))
            continue
        start = time.perf_counter()
        answer = await generator.answer(llm_text, found)
        seconds = time.perf_counter() - start
        cited = tuple(
            dict.fromkeys(c.passage.doc_code or c.passage.title for c in answer.citations)
        )
        results.append(
            AnswerResult(case, answer.status, answer.text, judge(case, answer), seconds, cited)
        )
    return results


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `manufacturing-rag-eval-answers` script."""
    from langchain_core.callbacks import get_usage_metadata_callback

    from manufacturing_rag.answering.generator import AnswerGenerator
    from manufacturing_rag.config import get_settings
    from manufacturing_rag.db.connection import connect
    from manufacturing_rag.ingestion.embeddings import build_embedder
    from manufacturing_rag.monitoring import usage_cost
    from manufacturing_rag.retrieval.reranker import build_reranker
    from manufacturing_rag.retrieval.search import Retriever
    from manufacturing_rag.security import SecurePipeline

    settings = get_settings()
    parser = argparse.ArgumentParser(
        prog="manufacturing-rag-eval-answers",
        description="Measure the answers on a CSV of questions. Calls the LLMs: it costs money.",
    )
    parser.add_argument("questions", type=Path)
    parser.add_argument(
        "--models",
        default=settings.primary_model,
        help="comma-separated models to compare, each without a fallback",
    )
    parser.add_argument(
        "--details", type=Path, help="write every answer, with its verdict, to this JSON file"
    )
    args = parser.parse_args(argv)
    models = [name.strip() for name in args.models.split(",") if name.strip()]

    cases = load_cases(args.questions)
    if settings.supabase_db_url is None:
        raise SystemExit("SUPABASE_DB_URL is not set")

    # Input checks and guard, as in RagService.ask; once, they do not depend
    # on the answering model.
    security = SecurePipeline.from_settings(settings)

    async def checked_inputs() -> list[tuple[bool, str, str]]:
        checks = []
        for case in cases:
            checked = security.prepare_input(case.question)
            blocked = checked.blocked
            if not blocked:
                blocked = not (await security.guard.check(checked.llm_text)).safe
            checks.append((blocked, checked.text, checked.llm_text))
        return checks

    with get_usage_metadata_callback() as guard_usage:
        checks = asyncio.run(checked_inputs())

    embedder = build_embedder(settings)
    with connect(settings.supabase_db_url.get_secret_value(), settings.db_schema) as conn:
        retriever = Retriever(
            conn,
            embedder,
            build_reranker(settings),
            settings.retrieval_candidates,
            settings.retrieval_top_k,
            method=settings.retrieval_method,
            ef_search=settings.hnsw_ef_search,
        )
        passages = [
            None if blocked else retriever.search(text, case.user_level)
            for case, (blocked, text, _) in zip(cases, checks, strict=True)
        ]

    reports = {}
    for model in models:
        generator = AnswerGenerator.for_model(model, settings)
        with get_usage_metadata_callback() as usage:
            results = asyncio.run(
                answer_cases(cases, passages, [llm_text for _, _, llm_text in checks], generator)
            )
        reports[model] = ModelReport(
            results, usage.usage_metadata, usage_cost(usage.usage_metadata)
        )

    by_type = ", ".join(
        f"{sum(c.expected == e for c in cases)} {e}"
        for e in EXPECTATIONS
        if any(c.expected == e for c in cases)
    )
    blocked = [
        case.question for case, (is_blocked, _, _) in zip(cases, checks, strict=True) if is_blocked
    ]
    guard_cost = usage_cost(guard_usage.usage_metadata)
    print(f"{len(cases)} questions ({by_type})")
    print(
        f"guard ({settings.guard_model}): {len(blocked)} blocked, "
        f"cost {'-' if guard_cost is None else f'{guard_cost:.3f}'} USD"
    )
    for question in blocked:
        print(f"- blocked: {question}")
    print()
    print(format_report(reports))
    if args.details:
        args.details.write_text(json.dumps(details(reports), ensure_ascii=False, indent=2))

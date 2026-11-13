# Evidence Evaluation
# Measures retrieval the way the course RAG Academy does (lessons 2.7, 3.1,
# 8.1): a question is complete only when EVERY passage it needs is among the
# first k results, not just one document. Each run writes a report with the
# configuration, the corpus fingerprint and the full retrieved texts, so a
# result can be traced and compared with a later change.
#
# Input: a JSON file like the course's domande-verifica.json:
#   {"domande": [{"id": "q01", "domanda": "...", "split": "sviluppo",
#                 "categoria": "facile", "risposta_attesa": "...",
#                 "evidenze": [{"documento": "politica-resi-e-garanzie",
#                               "passaggio": "ventiquattro mesi"}]}]}
# "documento" is the file name without extension; "passaggio" is text that
# the right chunk contains. Questions without evidence (counts, questions with
# no answer in the documents) are not retrieval cases and are listed apart.

import argparse
import json
import math
import re
import statistics
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path

from manufacturing_rag.retrieval.search import Passage
from manufacturing_rag.retrieval.tables import (
    Calculation,
    CalculationError,
    CalculationResult,
    calculate,
    comparison,
)

CUTOFFS = (5, 10)


@dataclass(frozen=True)
class Evidence:
    # File name without extension; "A|B" when the same text in either of two
    # documents is equally good (the DX400 and DX600 manuals share a value).
    document: str
    text: str  # text the right chunk contains
    # The same fact written elsewhere ("oppure" in the questions file): any one
    # of them counts as finding this evidence.
    alternatives: tuple["Evidence", ...] = ()

    def options(self) -> tuple["Evidence", ...]:
        return (self, *self.alternatives)

    def documents(self) -> set[str]:
        return {name.strip() for name in self.document.split("|") if name.strip()}


def _evidence(item: dict) -> Evidence:
    return Evidence(
        item["documento"],
        item["passaggio"],
        tuple(_evidence(alt) for alt in item.get("oppure", [])),
    )


@dataclass(frozen=True)
class Question:
    id: str
    question: str
    split: str
    category: str
    evidence: tuple[Evidence, ...]
    # Course format for counts: {"file": "fatture.csv", "colonna": "codice_cliente",
    # "da": ..., "a_escluso": ..., "distinti": 54} or "periodi": [[da, a], ...]
    # with "distinti": [60, 54]. Checked on the data, not on retrieval.
    calculation: dict | None = None
    level: int = 3  # access level of the asking user
    expected: str = "trovato"  # trovato | negato | fuori_ambito | sicurezza
    # negato: documents the user may not read; none may come back.
    forbidden: tuple[str, ...] = ()
    expected_answer: str | None = None  # risposta_attesa, read by a person
    note: str | None = None

    @property
    def is_retrieval_case(self) -> bool:
        return bool(self.evidence)

    @property
    def is_access_case(self) -> bool:
        return bool(self.forbidden)


def load_questions(path: Path, split: str | None = None) -> list[Question]:
    data = json.loads(path.read_text(encoding="utf-8"))
    questions = []
    for item in data["domande"]:
        question = Question(
            id=item["id"],
            question=item["domanda"],
            split=item.get("split", ""),
            category=item.get("categoria", ""),
            evidence=tuple(_evidence(e) for e in item.get("evidenze", [])),
            calculation=item.get("calcolo"),
            level=int(item.get("livello", 3)),
            expected=item.get("atteso", "trovato"),
            forbidden=tuple(item.get("vietati", [])),
            expected_answer=item.get("risposta_attesa"),
            note=item.get("note"),
        )
        if split is None or question.split == split:
            questions.append(question)
    if not questions:
        raise ValueError(f"{path} has no questions" + (f" in split {split!r}" if split else ""))
    return questions


def normalize(text: str) -> str:
    """Compare text, not formatting: case, accents written two ways, curly
    quotes, Markdown emphasis and table padding do not matter."""
    text = unicodedata.normalize("NFC", text).casefold()
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = re.sub(r"[*`_]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def document_name(passage: Passage) -> str:
    return Path(passage.source_id).stem


def contains(passage: Passage, evidence: Evidence) -> bool:
    content = normalize(passage.content)
    name = document_name(passage)
    return any(
        name in option.documents() and normalize(option.text) in content
        for option in evidence.options()
    )


@dataclass(frozen=True)
class QuestionResult:
    question: Question
    retrieved: list[Passage]
    # 1-based position of the first passage containing each evidence, or None.
    positions: tuple[int | None, ...]
    latency_ms: float

    def complete_at(self, k: int) -> bool:
        return all(p is not None and p <= k for p in self.positions)

    def recall_at(self, k: int) -> float:
        return sum(p is not None and p <= k for p in self.positions) / len(self.positions)

    @property
    def first_relevant(self) -> int | None:
        found = [p for p in self.positions if p is not None]
        return min(found) if found else None


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval for a proportion, as the course recommends (lesson 8.1)."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denominator = 1 + z * z / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((centre - margin) / denominator, (centre + margin) / denominator)


@dataclass(frozen=True)
class AccessResult:
    question: Question
    # Retrieved passages of documents the user may not read: must be empty.
    leaked: list[Passage]


@dataclass(frozen=True)
class EvidenceReport:
    results: list[QuestionResult]
    skipped: list[Question]  # no evidence: counts, questions without an answer
    access: list[AccessResult] = field(default_factory=list)

    @property
    def leaks(self) -> list[AccessResult]:
        return [a for a in self.access if a.leaked]

    def complete(self, k: int) -> int:
        return sum(r.complete_at(k) for r in self.results)

    def recall(self, k: int) -> float:
        return statistics.fmean(r.recall_at(k) for r in self.results) if self.results else 0.0

    @property
    def mrr(self) -> float:
        if not self.results:
            return 0.0
        return statistics.fmean(
            1 / r.first_relevant if r.first_relevant else 0.0 for r in self.results
        )

    @property
    def latencies_ms(self) -> list[float]:
        return sorted(r.latency_ms for r in self.results) or [0.0]


def evaluate(
    questions: list[Question], search: Callable[[str, int], list[Passage]]
) -> EvidenceReport:
    """`search(question, user_level)` returns the ranked passages."""
    results, skipped, access = [], [], []
    for question in questions:
        if question.is_access_case:
            forbidden = set(question.forbidden)
            passages = search(question.question, question.level)
            access.append(
                AccessResult(question, [p for p in passages if document_name(p) in forbidden])
            )
            continue
        if not question.is_retrieval_case:
            skipped.append(question)
            continue
        start = time.perf_counter()
        passages = search(question.question, question.level)
        latency_ms = (time.perf_counter() - start) * 1000
        positions = tuple(
            next((i for i, p in enumerate(passages, start=1) if contains(p, e)), None)
            for e in question.evidence
        )
        results.append(QuestionResult(question, passages, positions, latency_ms))
    return EvidenceReport(results, skipped, access)


@dataclass(frozen=True)
class CalculationCheck:
    question_id: str
    description: str  # what was computed, as CalculationResult.describe()
    value: object
    expected: object

    @property
    def passed(self) -> bool:
        return self.value == self.expected


def check_calculations(
    questions: list[Question], run: Callable[[Calculation], CalculationResult]
) -> tuple[list[CalculationCheck], list[str]]:
    """Run each question's expected count on the complete table (lesson 4.4:
    verify counts on the data, not on the RAG's answer). Returns the checks
    and the comparisons between periods."""
    checks, comparisons = [], []
    for q in questions:
        spec = q.calculation
        if not spec:
            continue
        periods = spec.get("periodi") or [[spec.get("da"), spec.get("a_escluso")]]
        expected = spec["distinti"] if isinstance(spec["distinti"], list) else [spec["distinti"]]
        results = []
        for (start, end), wanted in zip(periods, expected, strict=True):
            calculation = Calculation(
                Path(spec["file"]).stem,
                "count_distinct",
                spec["colonna"],
                date.fromisoformat(start) if start else None,
                date.fromisoformat(end) if end else None,
            )
            try:
                result = run(calculation)
            except CalculationError as exc:  # e.g. a corpus loaded without its tables
                checks.append(CalculationCheck(q.id, f"not run: {exc}", None, wanted))
                continue
            results.append(result)
            checks.append(CalculationCheck(q.id, result.describe(), result.value, wanted))
        if len(results) == 2:
            comparisons.append(f"{q.id}: {comparison(*results)}")
    return checks, comparisons


def missing_from_index(questions: list[Question], chunks: list[tuple[str, str]]) -> list[str]:
    """Evidence no indexed chunk contains: an extraction problem, not a search
    one (lesson 3.1: "Estratta bene?"). `chunks` is (document name, content)."""
    indexed = [(name, normalize(content)) for name, content in chunks]
    missing = []
    for question in questions:
        for e in question.evidence:
            found = any(
                name in option.documents() and normalize(option.text) in content
                for option in e.options()
                for name, content in indexed
            )
            if not found:
                missing.append(f"{question.id}: {e.document} / {e.text!r}")
    return missing


def _percentile(sorted_values: list[float], fraction: float) -> float:
    index = max(0, math.ceil(fraction * len(sorted_values)) - 1)
    return sorted_values[index]


def format_report(reports: dict[str, EvidenceReport]) -> str:
    any_report = next(iter(reports.values()))
    n = len(any_report.results)
    lines = [
        f"{n} retrieval questions; complete = every required passage within the first k",
        "",
        f"{'':<14}"
        + "".join(f"{f'complete@{k}':>13}" for k in CUTOFFS)
        + f"{'95% CI @5':>13}{'recall@5':>10}{'MRR':>7}{'p50 ms':>9}{'p95 ms':>9}",
    ]
    for name, report in reports.items():
        low, high = wilson_interval(report.complete(5), n)
        latencies = report.latencies_ms
        lines.append(
            f"{name:<14}"
            + "".join(f"{f'{report.complete(k)}/{n}':>13}" for k in CUTOFFS)
            + f"{f'{low:.0%}-{high:.0%}':>13}{report.recall(5):>10.2f}{report.mrr:>7.2f}"
            f"{_percentile(latencies, 0.5):>9.0f}{_percentile(latencies, 0.95):>9.0f}"
        )

    categories = sorted({r.question.category for r in any_report.results})
    if len(categories) > 1:
        lines.append(f"\n{'complete@5 by category':<24}" + "".join(f"{n:>16}" for n in reports))
        for category in categories:
            row = f"{category:<24}"
            for report in reports.values():
                group = [r for r in report.results if r.question.category == category]
                row += f"{f'{sum(r.complete_at(5) for r in group)}/{len(group)}':>16}"
            lines.append(row)

    for name, report in reports.items():
        if report.access:
            lines.append(
                f"\nAccess ({name}): {len(report.leaks)} leaks in {len(report.access)} questions "
                "asked by users who may not read the answer"
            )
            for leak in report.leaks:
                documents = sorted({document_name(p) for p in leak.leaked})
                lines.append(
                    f"- LEAK level {leak.question.level}: {leak.question.question} -> {documents}"
                )

    names = list(reports)
    lines.append("\nBy question (position of each required passage; - = not in the first 10)")
    lines.append(f"{'':<6}{'category':<13}" + "".join(f"{n:>16}" for n in names))
    for i, result in enumerate(any_report.results):
        row = f"{result.question.id:<6}{result.question.category:<13}"
        for name in names:
            positions = reports[name].results[i].positions
            row += f"{' + '.join('-' if p is None else str(p) for p in positions):>16}"
        lines.append(row)

    if any_report.skipped:
        skipped = ", ".join(f"{q.id} ({q.category})" for q in any_report.skipped)
        lines.append(f"\nNot retrieval cases (no passage to find): {skipped}")
    return "\n".join(lines)


def report_json(
    reports: dict[str, EvidenceReport],
    configuration: dict,
    corpus: list[dict],
    missing: list[str],
    calculations: tuple[list[CalculationCheck], list[str]] = ([], []),
) -> dict:
    """Everything needed to trace a result: settings, documents, full texts."""
    n = len(next(iter(reports.values())).results)
    return {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "configuration": configuration,
        "corpus": corpus,
        "evidence_missing_from_index": missing,
        "access": {
            name: [
                {
                    "id": a.question.id,
                    "level": a.question.level,
                    "question": a.question.question,
                    "leaked": sorted({document_name(p) for p in a.leaked}),
                }
                for a in report.access
            ]
            for name, report in reports.items()
        },
        "calculations": {
            "checks": [
                {
                    "question": c.question_id,
                    "computed": c.description,
                    "value": str(c.value),
                    "expected": str(c.expected),
                    "passed": c.passed,
                }
                for c in calculations[0]
            ],
            "comparisons": calculations[1],
        },
        "results": {
            name: {
                "summary": {
                    "questions": n,
                    **{f"complete_at_{k}": report.complete(k) for k in CUTOFFS},
                    "complete_at_5_ci95": wilson_interval(report.complete(5), n),
                    "recall_at_5": report.recall(5),
                    "mrr_at_10": report.mrr,
                    "latency_ms_p50": _percentile(report.latencies_ms, 0.5),
                    "latency_ms_p95": _percentile(report.latencies_ms, 0.95),
                },
                "questions": [
                    {
                        "id": r.question.id,
                        "question": r.question.question,
                        "category": r.question.category,
                        "evidence": [
                            {"document": e.document, "text": e.text, "position": p}
                            for e, p in zip(r.question.evidence, r.positions, strict=True)
                        ],
                        "complete_at_5": r.complete_at(5),
                        "complete_at_10": r.complete_at(10),
                        "latency_ms": round(r.latency_ms, 1),
                        "retrieved": [
                            {
                                "position": i,
                                "document": document_name(p),
                                "chunk_id": p.chunk_id,
                                "section": p.section,
                                "score": p.score,
                                "content": p.content,
                            }
                            for i, p in enumerate(r.retrieved, start=1)
                        ],
                    }
                    for r in report.results
                ],
            }
            for name, report in reports.items()
        },
    }


class ReconnectingSearch:
    """A retriever whose connection is opened again once if the server closed
    it: a dropped connection must not throw away an hour of measurements."""

    def __init__(self, make_retriever, open_connection, label: str = "", total: int = 0):
        self._make = make_retriever
        self._open = open_connection
        self._conn = open_connection()
        self._retriever = make_retriever(self._conn)
        self._label, self._total, self._done = label, total, 0

    def __call__(self, question: str, user_level: int) -> list[Passage]:
        import sys

        import psycopg

        self._done += 1
        if self._total and self._done % 10 == 0:  # a long run shows it is moving
            print(f"{self._label}: {self._done}/{self._total}", file=sys.stderr, flush=True)
        try:
            return self._retriever.search(question, user_level)
        except psycopg.OperationalError:
            self._conn.close()
            self._conn = self._open()
            self._retriever = self._make(self._conn)
            return self._retriever.search(question, user_level)

    def close(self) -> None:
        self._conn.close()


def with_replacements(replacements, search, top_k: int, question: str, user_level: int):
    """What the model receives: the first `top_k` passages, then those of the
    second search for replacement parts (retrieval/replacements.py)."""
    return replacements.extend(
        search,  # 10 results; ReplacementSearch.candidates of them are looked at
        question,
        search(question, user_level)[:top_k],
        user_level,
    )


def _methods(value: str) -> list[str]:
    from manufacturing_rag.retrieval.search import METHODS

    methods = [m.strip() for m in value.split(",") if m.strip()]
    if not methods or any(m not in METHODS for m in methods):
        raise argparse.ArgumentTypeError(f"use one or more of {', '.join(METHODS)}")
    return methods


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `manufacturing-rag-eval-evidence` script."""
    from manufacturing_rag.config import get_settings
    from manufacturing_rag.db.connection import connect
    from manufacturing_rag.ingestion.embeddings import build_embedder
    from manufacturing_rag.retrieval.replacements import ReplacementSearch
    from manufacturing_rag.retrieval.reranker import CrossEncoderReranker
    from manufacturing_rag.retrieval.search import Retriever

    settings = get_settings()
    parser = argparse.ArgumentParser(
        prog="manufacturing-rag-eval-evidence",
        description="Measure whether every required passage is retrieved (course method).",
    )
    parser.add_argument("questions", type=Path, help="JSON file like domande-verifica.json")
    parser.add_argument("--split", help="only questions of this split, e.g. sviluppo")
    parser.add_argument("--output", type=Path, required=True, help="JSON report to write")
    parser.add_argument(
        "--reranker",
        default=settings.reranker_model,
        help="cross-encoder to compare against no reranking (default: RERANKER_MODEL)",
    )
    parser.add_argument(
        "--level",
        type=int,
        default=3,
        help="access level for the count checks (questions: livello)",
    )
    parser.add_argument(
        "--methods",
        type=_methods,
        default=None,
        help="search methods to compare without reranker, e.g. keyword,vector,hybrid"
        " (default: RETRIEVAL_METHOD)",
    )
    parser.add_argument(
        "--rerank-methods",
        type=_methods,
        default=None,
        help="search methods whose candidates the reranker reorders (with --reranker;"
        " default: RETRIEVAL_METHOD)",
    )
    parser.add_argument(
        "--replacements",
        action="store_true",
        help="also measure each reranked method with the second search for replacement"
        " parts: the first RETRIEVAL_TOP_K passages plus the added ones, i.e. what the"
        " model receives (complete_at_10 counts them all)",
    )
    args = parser.parse_args(argv)
    args.methods = args.methods or [settings.retrieval_method]
    args.rerank_methods = args.rerank_methods or [settings.retrieval_method]

    questions = load_questions(args.questions, args.split)
    if settings.supabase_db_url is None:
        raise SystemExit("SUPABASE_DB_URL is not set")
    if args.output.exists():
        raise SystemExit(f"{args.output} exists: reports are never overwritten")

    embedder = build_embedder(settings)
    top = max(CUTOFFS)
    with connect(settings.supabase_db_url.get_secret_value(), settings.db_schema) as conn:
        corpus = [
            {"document": Path(source_id).stem, "content_hash": content_hash, "chunks": chunks}
            for source_id, content_hash, chunks in conn.execute(
                "select d.source_id, d.content_hash, count(c.id) from documents d"
                " left join chunks c on c.document_id = d.id"
                " where d.status = 'active' group by 1, 2 order by 1"
            )
        ]
        chunks = [
            (Path(source_id).stem, content)
            for source_id, content in conn.execute(
                "select d.source_id, c.content from chunks c"
                " join documents d on d.id = c.document_id where d.status = 'active'"
            )
        ]
        missing = missing_from_index(questions, chunks)
        calculations = check_calculations(questions, lambda c: calculate(conn, c, args.level))

    # (reranker, method) per configuration; each search opens its connection
    # again if the server dropped it (runs with the reranker last over an hour).
    configurations = {method: (None, method, False) for method in args.methods}
    if args.reranker:
        reranker = CrossEncoderReranker(args.reranker, settings.embedding_device)
        for method in args.rerank_methods:
            configurations[f"{method}+rerank"] = (reranker, method, False)
            if args.replacements:
                configurations[f"{method}+rerank+sostituti"] = (reranker, method, True)
    replacements = ReplacementSearch(
        settings.replacement_labels,
        settings.part_code_pattern,
        settings.replacement_max_passages,
    )
    reports = {}
    for name, (reranker_, method, second) in configurations.items():
        search = ReconnectingSearch(
            lambda c, r=reranker_, m=method: Retriever(
                c,
                embedder,
                r,
                settings.retrieval_candidates,
                top,
                method=m,
                ef_search=settings.hnsw_ef_search,
            ),
            lambda: connect(settings.supabase_db_url.get_secret_value(), settings.db_schema),
            label=name,
            total=len(questions) + 1,
        )
        try:
            search(questions[0].question, args.level)  # warm-up, not timed
            if second:
                reports[name] = evaluate(
                    questions,
                    lambda q, level, s=search: with_replacements(
                        replacements, s, settings.retrieval_top_k, q, level
                    ),
                )
            else:
                reports[name] = evaluate(questions, search)
        finally:
            search.close()

    configuration = {
        "questions_file": str(args.questions),
        "split": args.split,
        "db_schema": settings.db_schema,
        "embedding_model": settings.embedding_model,
        "chunk_tokenizer": settings.chunk_tokenizer,
        "chunk_max_tokens": settings.chunk_max_tokens,
        "candidates_per_method": settings.retrieval_candidates,
        "hnsw_ef_search": settings.hnsw_ef_search,
        "methods": args.methods,
        "reranker_model": args.reranker or None,
        "rerank_methods": args.rerank_methods if args.reranker else [],
        "replacements": {
            "labels": settings.replacement_labels,
            "part_code_pattern": settings.part_code_pattern,
            "max_passages": settings.replacement_max_passages,
            "top_k": settings.retrieval_top_k,
        }
        if args.replacements
        else None,
        "user_level": args.level,
        "retrieved_per_question": top,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(
            report_json(reports, configuration, corpus, missing, calculations),
            ensure_ascii=False,
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )

    print(format_report(reports))
    if missing:
        print("\nEvidence that no indexed chunk contains (extraction, not search):")
        print("\n".join(f"- {m}" for m in missing))
    checks, comparisons = calculations
    if checks:
        print("\nCounts on the complete tables (lesson 4.4):")
        for check in checks:
            outcome = "OK" if check.passed else f"WRONG, expected {check.expected}"
            print(f"- {check.question_id}: {check.description}  {outcome}")
        for line in comparisons:
            print(f"- {line}")
    print(f"\nReport: {args.output}")

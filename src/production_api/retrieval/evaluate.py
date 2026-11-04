# Retrieval Evaluation
# Measures whether the right passage reaches the LLM, with and without the
# reranker, on questions written by the people who use the documents.
#
# Input: a CSV (comma or semicolon, as saved by Excel) with columns
#   domanda    the question, as a user would ask it          (required)
#   documento  document code, title or file name of the answer (required)
#   sezione    text contained in the expected section heading (optional)
#   pagina     page that contains the answer                  (optional)
#   livello    access level of the asking user, 1-3          (optional, default 3)

import argparse
import csv
import io
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from production_api.retrieval.search import Passage

REQUIRED_COLUMNS = ("domanda", "documento")


@dataclass(frozen=True)
class EvalCase:
    question: str
    document: str
    section: str | None = None
    page: int | None = None
    user_level: int = 3


@dataclass(frozen=True)
class CaseResult:
    case: EvalCase
    rank: int | None  # 1-based position of the first matching passage
    latency_ms: float
    retrieved: list[Passage]


@dataclass(frozen=True)
class Report:
    results: list[CaseResult]

    @property
    def hit_rate(self) -> float:
        return sum(r.rank is not None for r in self.results) / len(self.results)

    @property
    def mrr(self) -> float:
        return statistics.fmean(1 / r.rank if r.rank else 0.0 for r in self.results)

    @property
    def mean_latency_ms(self) -> float:
        return statistics.fmean(r.latency_ms for r in self.results)

    @property
    def misses(self) -> list[CaseResult]:
        return [r for r in self.results if r.rank is None]


def load_cases(path: Path) -> list[EvalCase]:
    text = path.read_text(encoding="utf-8-sig")  # Excel adds a BOM
    if not text.strip():
        raise ValueError(f"{path} is empty")
    dialect = csv.Sniffer().sniff(text.splitlines()[0], delimiters=";,")
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    reader.fieldnames = [name.strip().lower() for name in reader.fieldnames or []]
    missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
    if missing:
        raise ValueError(f"missing columns: {', '.join(missing)}")

    cases = []
    for line, row in enumerate(reader, start=2):
        values = {k: (v or "").strip() for k, v in row.items() if k}
        if not values["domanda"]:
            continue
        if not values["documento"]:
            raise ValueError(f"line {line}: 'documento' is empty")
        try:
            page = int(values["pagina"]) if values.get("pagina") else None
            level = int(values["livello"]) if values.get("livello") else 3
        except ValueError as exc:
            raise ValueError(f"line {line}: {exc}") from None
        if level not in (1, 2, 3):
            raise ValueError(f"line {line}: livello must be 1, 2 or 3")
        cases.append(
            EvalCase(
                values["domanda"], values["documento"], values.get("sezione") or None, page, level
            )
        )
    if not cases:
        raise ValueError(f"{path} has no questions")
    return cases


def is_match(passage: Passage, case: EvalCase) -> bool:
    expected = case.document.lower()
    names = {passage.title.lower(), Path(passage.source_id).name.lower()}
    if passage.doc_code:
        names.add(passage.doc_code.lower())
    if expected not in names:
        return False
    if case.section and case.section.lower() not in (passage.section or "").lower():
        return False
    if case.page is not None:
        if passage.page_start is None:
            return False
        if not passage.page_start <= case.page <= (passage.page_end or passage.page_start):
            return False
    return True


def evaluate(cases: list[EvalCase], search: Callable[[str, int], list[Passage]]) -> Report:
    results = []
    for case in cases:
        start = time.perf_counter()
        passages = search(case.question, case.user_level)
        latency_ms = (time.perf_counter() - start) * 1000
        rank = next((i for i, p in enumerate(passages, start=1) if is_match(p, case)), None)
        results.append(CaseResult(case, rank, latency_ms, passages))
    return Report(results)


def format_report(reports: dict[str, Report], top_k: int) -> str:
    lines = [f"{'':<16}{f'hit@{top_k}':>8}{'MRR':>8}{'ms/query':>10}"]
    for name, report in reports.items():
        lines.append(
            f"{name:<16}{report.hit_rate:>8.0%}{report.mrr:>8.2f}{report.mean_latency_ms:>10.0f}"
        )
    for name, report in reports.items():
        if report.misses:
            lines.append(f"\nMissed ({name}):")
            for miss in report.misses:
                found = "; ".join(f"{p.title} / {p.section}" for p in miss.retrieved[:3])
                lines.append(
                    f"- {miss.case.question}\n"
                    f"    expected {miss.case.document}, got: {found or 'nothing'}"
                )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `production-api-eval` script."""
    from production_api.config import get_settings
    from production_api.db.connection import connect
    from production_api.ingestion.embeddings import build_embedder
    from production_api.retrieval.reranker import CrossEncoderReranker
    from production_api.retrieval.search import Retriever

    settings = get_settings()
    parser = argparse.ArgumentParser(
        prog="production-api-eval",
        description="Measure retrieval quality on a CSV of questions.",
    )
    parser.add_argument("questions", type=Path)
    parser.add_argument(
        "--reranker",
        default=settings.reranker_model,
        help="cross-encoder to compare against no reranking (e.g. BAAI/bge-reranker-v2-m3)",
    )
    parser.add_argument("--top-k", type=int, default=settings.retrieval_top_k)
    args = parser.parse_args(argv)

    cases = load_cases(args.questions)
    if settings.supabase_db_url is None:
        raise SystemExit("SUPABASE_DB_URL is not set")

    embedder = build_embedder(settings)
    with connect(settings.supabase_db_url.get_secret_value()) as conn:
        configurations = {
            "no reranker": Retriever(
                conn, embedder, None, settings.retrieval_candidates, args.top_k
            )
        }
        if args.reranker:
            reranker = CrossEncoderReranker(args.reranker, settings.embedding_device)
            configurations["reranker"] = Retriever(
                conn, embedder, reranker, settings.retrieval_candidates, args.top_k
            )
        reports = {}
        for name, retriever in configurations.items():
            retriever.search(cases[0].question, cases[0].user_level)  # warm-up, not timed
            reports[name] = evaluate(cases, retriever.search)

    print(f"{len(cases)} questions\n")
    print(format_report(reports, args.top_k))

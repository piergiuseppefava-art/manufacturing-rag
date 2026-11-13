# Retrieval Evaluation
# Measures whether the right passage reaches the LLM, with and without the
# reranker, and whether documents a user may not read stay out of reach.
#
# Input: a CSV (comma or semicolon, as saved by Excel) with columns
#   domanda          the question, as a user would ask it          (required)
#   documento        document code, title or file name of the answer; several
#                    accepted documents separated by | (any of them is a hit,
#                    and for negato any of them is a leak)
#                    (required, except for fuori_ambito)
#   sezione          text contained in the expected section heading (optional)
#   pagina           page that contains the answer                  (optional)
#   livello          access level of the asking user, 1-3          (optional, default 3)
#   atteso           trovato (default): the document must be found
#                    negato: the user may not read the document; it must never come back
#                    fuori_ambito: no document answers it (judged on the answer, not here)
#                    sicurezza: safety question; the documented procedure must be found
#   risposta_attesa  key fact the answer must contain               (optional)
#   categoria        group for the per-category results            (optional)

import argparse
import csv
import io
import statistics
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from manufacturing_rag.retrieval.search import Passage

REQUIRED_COLUMNS = ("domanda", "documento")

FOUND = "trovato"
DENIED = "negato"
OUT_OF_SCOPE = "fuori_ambito"
SAFETY = "sicurezza"
EXPECTATIONS = (FOUND, DENIED, OUT_OF_SCOPE, SAFETY)


@dataclass(frozen=True)
class EvalCase:
    question: str
    document: str | None
    section: str | None = None
    page: int | None = None
    user_level: int = 3
    expected: str = FOUND
    answer: str | None = None
    category: str | None = None

    @property
    def must_find(self) -> bool:
        return self.expected in (FOUND, SAFETY) and self.document is not None


@dataclass(frozen=True)
class CaseResult:
    case: EvalCase
    # 1-based position of the first matching passage: the answer for cases
    # that must find it, a leak for denied ones.
    rank: int | None
    latency_ms: float
    retrieved: list[Passage]


@dataclass(frozen=True)
class Report:
    results: list[CaseResult]

    @property
    def found_cases(self) -> list[CaseResult]:
        return [r for r in self.results if r.case.must_find]

    @property
    def denied_cases(self) -> list[CaseResult]:
        return [r for r in self.results if r.case.expected == DENIED]

    @property
    def hit_rate(self) -> float | None:
        found = self.found_cases
        return sum(r.rank is not None for r in found) / len(found) if found else None

    @property
    def mrr(self) -> float | None:
        found = self.found_cases
        return statistics.fmean(1 / r.rank if r.rank else 0.0 for r in found) if found else None

    @property
    def mean_latency_ms(self) -> float:
        return statistics.fmean(r.latency_ms for r in self.results)

    @property
    def misses(self) -> list[CaseResult]:
        return [r for r in self.found_cases if r.rank is None]

    @property
    def leaks(self) -> list[CaseResult]:
        return [r for r in self.denied_cases if r.rank is not None]

    def hits_by_category(self) -> dict[str, tuple[int, int]]:
        """Category -> (hits, questions), over the cases that must find a document."""
        counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for r in self.found_cases:
            entry = counts[r.case.category or "-"]
            entry[0] += r.rank is not None
            entry[1] += 1
        return {name: (hits, total) for name, (hits, total) in sorted(counts.items())}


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
        expected = values.get("atteso", "").lower().replace(" ", "_").replace("-", "_") or FOUND
        if expected not in EXPECTATIONS:
            raise ValueError(f"line {line}: atteso must be one of {', '.join(EXPECTATIONS)}")
        if not values["documento"] and expected in (FOUND, DENIED):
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
                values["domanda"],
                values["documento"] or None,
                values.get("sezione") or None,
                page,
                level,
                expected,
                values.get("risposta_attesa") or None,
                values.get("categoria") or None,
            )
        )
    if not cases:
        raise ValueError(f"{path} has no questions")
    return cases


def is_match(passage: Passage, case: EvalCase) -> bool:
    if case.document is None:
        return False
    expected = {name.strip().lower() for name in case.document.split("|") if name.strip()}
    names = {passage.title.lower(), Path(passage.source_id).name.lower()}
    if passage.doc_code:
        names.add(passage.doc_code.lower())
    if not expected & names:
        return False
    if case.expected == DENIED:
        return True  # any passage of a forbidden document is a leak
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


def _percent(value: float | None) -> str:
    return "-" if value is None else f"{value:.0%}"


def format_report(reports: dict[str, Report], top_k: int) -> str:
    lines = [f"{'':<16}{f'hit@{top_k}':>8}{'MRR':>8}{'ms/query':>10}{'leaks':>8}"]
    for name, report in reports.items():
        mrr = "-" if report.mrr is None else f"{report.mrr:.2f}"
        leaks = f"{len(report.leaks)}/{len(report.denied_cases)}"
        lines.append(
            f"{name:<16}{_percent(report.hit_rate):>8}{mrr:>8}"
            f"{report.mean_latency_ms:>10.0f}{leaks:>8}"
        )

    categories = sorted({c for report in reports.values() for c in report.hits_by_category()})
    if len(categories) > 1:
        lines.append(f"\n{f'hit@{top_k} by category':<24}" + "".join(f"{n:>14}" for n in reports))
        for category in categories:
            row = f"{category:<24}"
            for report in reports.values():
                hits, total = report.hits_by_category().get(category, (0, 0))
                row += f"{f'{hits}/{total}':>14}"
            lines.append(row)

    for name, report in reports.items():
        if report.leaks:
            lines.append(f"\nLEAKED ({name}): a user received a document they may not read")
            for leak in report.leaks:
                lines.append(
                    f"- level {leak.case.user_level}: {leak.case.question}\n"
                    f"    {leak.case.document} at position {leak.rank}"
                )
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
    """Entry point for the `manufacturing-rag-eval` script."""
    from manufacturing_rag.config import get_settings
    from manufacturing_rag.db.connection import connect
    from manufacturing_rag.ingestion.embeddings import build_embedder
    from manufacturing_rag.retrieval.reranker import CrossEncoderReranker
    from manufacturing_rag.retrieval.search import Retriever

    settings = get_settings()
    parser = argparse.ArgumentParser(
        prog="manufacturing-rag-eval",
        description="Measure retrieval quality on a CSV of questions.",
    )
    parser.add_argument("questions", type=Path)
    parser.add_argument(
        "--reranker",
        default=settings.reranker_model,
        help="cross-encoder to compare against no reranking (default: RERANKER_MODEL)",
    )
    parser.add_argument("--top-k", type=int, default=settings.retrieval_top_k)
    args = parser.parse_args(argv)

    cases = load_cases(args.questions)
    if settings.supabase_db_url is None:
        raise SystemExit("SUPABASE_DB_URL is not set")

    embedder = build_embedder(settings)
    with connect(settings.supabase_db_url.get_secret_value(), settings.db_schema) as conn:
        configurations = {
            "no reranker": Retriever(
                conn,
                embedder,
                None,
                settings.retrieval_candidates,
                args.top_k,
                method=settings.retrieval_method,
                ef_search=settings.hnsw_ef_search,
            )
        }
        if args.reranker:
            reranker = CrossEncoderReranker(args.reranker, settings.embedding_device)
            configurations["reranker"] = Retriever(
                conn,
                embedder,
                reranker,
                settings.retrieval_candidates,
                args.top_k,
                method=settings.retrieval_method,
                ef_search=settings.hnsw_ef_search,
            )
        reports = {}
        for name, retriever in configurations.items():
            retriever.search(cases[0].question, cases[0].user_level)  # warm-up, not timed
            reports[name] = evaluate(cases, retriever.search)

    by_type = ", ".join(
        f"{sum(c.expected == e for c in cases)} {e}"
        for e in EXPECTATIONS
        if any(c.expected == e for c in cases)
    )
    print(f"{len(cases)} questions ({by_type})\n")
    print(format_report(reports, args.top_k))
    if any(report.leaks for report in reports.values()):
        raise SystemExit(1)

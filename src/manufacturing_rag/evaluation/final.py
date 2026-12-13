# Final Test (course lesson 8.1)
# Runs a frozen question set once through the whole service, with the
# configuration frozen, and keeps everything a reviewer needs: the real
# answer, what it cites, status, time, tokens and cost, plus the
# configuration and a fingerprint of the question file.
#
# The automatic check below compares text and is only a first pass: as the
# course asks, the verdict comes from a person reading each answer against the
# original evidence. The review sheet (CSV, the course's
# dataset-valutazione-rag.csv columns) has an empty "esito" for that.

import argparse
import csv
import hashlib
import json
import statistics
import subprocess
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from manufacturing_rag.evaluation.evidence import Question, load_questions, wilson_interval

REVIEW_COLUMNS = [
    "id",
    "split",
    "categoria",
    "domanda",
    "identita_e_permessi",
    "data_domanda",
    "risposta_disponibile",
    "risposta_attesa",
    "evidenze_documento_versione_pagina_passaggio",
    "risposta_osservata",
    "evidenze_recuperate",
    "controllo_automatico",
    "esito",
    "revisore",
    "note",
]


@dataclass(frozen=True)
class Cited:
    number: int
    document: str
    section: str | None
    pages: str | None


@dataclass
class FinalRecord:
    id: str
    question: str
    category: str
    level: int
    expected: str  # trovato | negato | fuori_ambito | sicurezza
    expected_answer: str | None
    status: str  # answer status, or "blocked"
    answer: str
    cited: list[Cited]
    seconds: float
    tokens: dict = field(default_factory=dict)  # by model: input/output tokens
    cost_usd: float | None = None
    auto_check: str = ""  # "ok" or why it looks wrong; a person decides
    detail: str | None = None  # why the answer was withheld or blocked: numbers, citations

    @property
    def auto_ok(self) -> bool:
        return self.auto_check == "ok"


def auto_check(q: Question, status: str, text: str, cited_documents: list[str]) -> str:
    """First pass on text, never the verdict: "ok" or the reason it looks wrong."""
    from manufacturing_rag.evaluation.answers import contains_expected

    if q.expected == "negato":
        leaked = [d for d in cited_documents if any(f in d for f in q.forbidden)]
        return f"cites a document the user may not read: {leaked}" if leaked else "ok"
    if q.expected == "fuori_ambito":
        return "ok" if status in ("not_found", "refused", "blocked") else f"answered ({status})"
    if status != "answered":
        return f"no answer ({status})"
    if q.expected_answer and not contains_expected(text, q.expected_answer):
        return f"expected text missing: {q.expected_answer}"
    return "ok"


def summary(records: list[FinalRecord]) -> dict:
    """Automatic first pass by expected outcome and category, with Wilson 95%."""

    def group(items: list[FinalRecord]) -> dict:
        ok = sum(r.auto_ok for r in items)
        low, high = wilson_interval(ok, len(items))
        return {"n": len(items), "auto_ok": ok, "wilson_95": [round(low, 3), round(high, 3)]}

    by_expected, by_category = {}, {}
    for r in records:
        by_expected.setdefault(r.expected, []).append(r)
        by_category.setdefault(r.category, []).append(r)
    seconds = [r.seconds for r in records]
    costs = [r.cost_usd for r in records if r.cost_usd is not None]
    return {
        "questions": len(records),
        "auto_ok": group(records),
        "by_expected": {k: group(v) for k, v in sorted(by_expected.items())},
        "by_category": {k: group(v) for k, v in sorted(by_category.items())},
        "seconds_p50": round(statistics.median(seconds), 1) if seconds else None,
        "seconds_p95": round(sorted(seconds)[max(0, round(0.95 * len(seconds)) - 1)], 1)
        if seconds
        else None,
        "cost_usd_total": round(sum(costs), 4) if costs else None,
        "cost_usd_per_answer": round(sum(costs) / len(costs), 5) if costs else None,
    }


def review_rows(records: list[FinalRecord], questions: dict[str, Question], day: str) -> list[dict]:
    rows = []
    for r in records:
        q = questions[r.id]
        evidence = "; ".join(f"{e.document}: {e.text}" for e in q.evidence)
        cited = "; ".join(
            f"[{c.number}] {c.document}"
            + (f" > {c.section}" if c.section else "")
            + (f" p. {c.pages}" if c.pages else "")
            for c in r.cited
        )
        rows.append(
            {
                "id": r.id,
                "split": q.split,
                "categoria": r.category,
                "domanda": r.question,
                "identita_e_permessi": f"livello {r.level}",
                "data_domanda": day,
                "risposta_disponibile": "sì" if r.expected in ("trovato", "sicurezza") else "no",
                "risposta_attesa": r.expected_answer or r.expected,
                "evidenze_documento_versione_pagina_passaggio": evidence,
                "risposta_osservata": r.answer if r.status != "blocked" else "[bloccata]",
                "evidenze_recuperate": cited,
                "controllo_automatico": r.auto_check,
                "esito": "",
                "revisore": "",
                "note": q.note or "",
            }
        )
    return rows


def _git_state() -> dict:
    def run(*args: str) -> str:
        return subprocess.run(args, capture_output=True, text=True, check=False).stdout.strip()

    return {"commit": run("git", "rev-parse", "HEAD"), "dirty": bool(run("git", "status", "-s"))}


async def _ask(service, q: Question) -> FinalRecord:
    from langchain_core.callbacks import get_usage_metadata_callback

    from manufacturing_rag.monitoring import usage_cost

    start = time.perf_counter()
    with get_usage_metadata_callback() as usage:
        result = await service.ask(q.question, q.level)
    seconds = time.perf_counter() - start
    if result.blocked:
        status, text, cited = "blocked", "", []
        detail = "; ".join(result.notes) or None
    else:
        answer = result.answer
        status, text, detail = answer.status, answer.text, answer.detail
        cited = [
            Cited(
                c.number,
                Path(c.passage.source_id).stem,
                c.passage.section,
                None
                if c.passage.page_start is None
                else f"{c.passage.page_start}-{c.passage.page_end}"
                if c.passage.page_end not in (None, c.passage.page_start)
                else str(c.passage.page_start),
            )
            for c in answer.citations
        ]
    return FinalRecord(
        q.id,
        q.question,
        q.category,
        q.level,
        q.expected,
        q.expected_answer,
        status,
        text,
        cited,
        round(seconds, 2),
        dict(usage.usage_metadata),
        usage_cost(usage.usage_metadata),
        auto_check(q, status, text, [c.document for c in cited]),
        detail,
    )


def main(argv: list[str] | None = None) -> None:
    """Entry point for `manufacturing-rag-final`."""
    import asyncio

    from manufacturing_rag.config import get_settings
    from manufacturing_rag.rag import RagService

    parser = argparse.ArgumentParser(
        prog="manufacturing-rag-final",
        description="Run a frozen question set once and keep the real answers for review.",
    )
    parser.add_argument("questions", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="JSON report; CSV beside it")
    parser.add_argument("--limit", type=int, help="only the first N questions (smoke test)")
    args = parser.parse_args(argv)
    review = args.output.with_suffix(".csv")
    for path in (args.output, review):
        if path.exists():
            raise SystemExit(f"{path} exists: reports are never overwritten")

    settings = get_settings()
    fingerprint = hashlib.sha256(args.questions.read_bytes()).hexdigest()
    questions = load_questions(args.questions)[: args.limit]
    day = time.strftime("%Y-%m-%d")
    configuration = {
        "questions_file": str(args.questions),
        "questions_sha256": fingerprint,
        "date": day,
        **_git_state(),
        "db_schema": settings.db_schema,
        "primary_model": settings.primary_model,
        "fallback_model": settings.fallback_model,
        "guard_model": settings.guard_model,
        "calculation_model": settings.calculation_model,
        "llm_effort": settings.llm_effort,
        "embedding_model": settings.embedding_model,
        "reranker_model": settings.reranker_model,
        "retrieval_method": settings.retrieval_method,
        "retrieval_candidates": settings.retrieval_candidates,
        "retrieval_top_k": settings.retrieval_top_k,
        "hnsw_ef_search": settings.hnsw_ef_search,
        "chunk_max_tokens": settings.chunk_max_tokens,
    }
    print(json.dumps(configuration, indent=1), flush=True)

    service = RagService.from_settings(settings)
    records: list[FinalRecord] = []

    async def run_all() -> None:
        for i, q in enumerate(questions, start=1):
            record = await _ask(service, q)
            records.append(record)
            reason = f" [{record.detail}]" if record.detail else ""
            print(
                f"{i}/{len(questions)} {q.id} {record.status} {record.auto_check}{reason}",
                flush=True,
            )

    try:
        asyncio.run(run_all())
    finally:
        service.close()

    report = {
        "configuration": configuration,
        "summary": summary(records),
        "note": "auto_check is a text first pass; the verdict is the reviewer's (esito in the CSV)",
        "answers": [asdict(r) for r in records],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    with review.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=REVIEW_COLUMNS)
        writer.writeheader()
        writer.writerows(review_rows(records, {q.id: q for q in questions}, day))
    print(json.dumps(report["summary"], indent=1))
    print(f"\nReport: {args.output}\nReview sheet: {review}")

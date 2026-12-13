# Follow-up Evaluation
# Each dialogue is played through the whole service as a user of its level:
# the earlier turns are really asked and their answers become the
# conversation, then the last turn is rewritten and answered. For the last
# turn the report keeps:
#   - whether the evidence is among the passages given to the model, for the
#     question as typed and as rewritten (does rewriting make search work?);
#   - the answer to the rewritten question, with the same automatic first
#     check as the final test (a person reads it for the verdict).
#
# Input: a JSON file like eval/dialoghi-companybrain.json; its expectations
# (atteso, risposta_attesa, evidenze, vietati) apply to the last turn.

import argparse
import asyncio
import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from manufacturing_rag.audit import Turn
from manufacturing_rag.evaluation.evidence import Question, _evidence, contains, document_name
from manufacturing_rag.evaluation.final import _git_state, auto_check
from manufacturing_rag.retrieval.search import Passage

# Statuses whose answer enters the conversation, as in the audit log.
USABLE = ("answered", "not_found")


@dataclass(frozen=True)
class Dialogue:
    id: str
    turns: tuple[str, ...]
    last: Question  # the last turn, with the expectations


def load_dialogues(path: Path) -> list[Dialogue]:
    data = json.loads(path.read_text(encoding="utf-8"))
    dialogues = []
    for item in data["dialoghi"]:
        turns = tuple(item["turni"])
        if len(turns) < 2:
            raise ValueError(f"{item['id']}: a dialogue needs at least two turns")
        last = Question(
            id=item["id"],
            question=turns[-1],
            split=item.get("split", "sviluppo"),
            category=item.get("categoria", ""),
            evidence=tuple(_evidence(e) for e in item.get("evidenze", [])),
            level=int(item["livello"]),
            expected=item.get("atteso", "trovato"),
            forbidden=tuple(item.get("vietati", [])),
            expected_answer=item.get("risposta_attesa"),
            note=item.get("note"),
        )
        dialogues.append(Dialogue(item["id"], turns, last))
    if not dialogues:
        raise ValueError(f"{path} has no dialogues")
    return dialogues


def evidence_found(question: Question, passages: list[Passage]) -> bool | None:
    """Every evidence among the passages; None when the question has none."""
    if not question.evidence:
        return None
    return all(any(contains(p, e) for p in passages) for e in question.evidence)


def leaked(question: Question, passages: list[Passage]) -> list[str]:
    """Forbidden documents among the passages: must always be empty."""
    names = {document_name(p) for p in passages}
    return sorted(n for n in names if any(f in n for f in question.forbidden))


@dataclass
class DialogueRecord:
    id: str
    category: str
    level: int
    expected: str
    expected_answer: str | None
    earlier: list[dict]  # earlier turns: question, status, answer
    question: str  # last turn as typed
    standalone: str  # as rewritten (the same when kept as typed)
    evidence_as_typed: bool | None
    evidence_rewritten: bool | None
    leaked: list[str]
    status: str
    answer: str
    cited: list[str]
    auto_check: str
    seconds: float
    tokens: dict = field(default_factory=dict)
    cost_usd: float | None = None
    detail: str | None = None  # why the last answer was withheld or blocked

    @property
    def rewritten(self) -> bool:
        return self.standalone != self.question


async def play(service, dialogue: Dialogue) -> DialogueRecord:
    from langchain_core.callbacks import get_usage_metadata_callback

    from manufacturing_rag.monitoring import usage_cost

    q = dialogue.last
    start = time.perf_counter()
    with get_usage_metadata_callback() as usage:
        history: list[Turn] = []
        earlier = []
        for turn in dialogue.turns[:-1]:
            asked = await service.standalone_question(turn, history)
            result = await service.ask(asked, q.level)
            status = "blocked" if result.blocked else result.answer.status
            text = "" if result.blocked else result.answer.text
            earlier.append(
                {
                    "question": turn,
                    "asked": asked,
                    "status": status,
                    "answer": text,
                    "detail": _detail(result),
                }
            )
            if status in USABLE:
                history.append(Turn(asked, text))

        standalone = await service.standalone_question(q.question, history)
        as_typed = await asyncio.to_thread(service.search, q.question, q.level)
        rewritten = (
            as_typed
            if standalone == q.question
            else await asyncio.to_thread(service.search, standalone, q.level)
        )
        result = await service.ask(standalone, q.level)
    seconds = time.perf_counter() - start

    if result.blocked:
        status, text, cited = "blocked", "", []
    else:
        status, text = result.answer.status, result.answer.text
        cited = [Path(c.passage.source_id).stem for c in result.answer.citations]
    return DialogueRecord(
        dialogue.id,
        q.category,
        q.level,
        q.expected,
        q.expected_answer,
        earlier,
        q.question,
        standalone,
        evidence_found(q, as_typed),
        evidence_found(q, rewritten),
        leaked(q, as_typed + rewritten),
        status,
        text,
        cited,
        auto_check(q, status, text, cited),
        round(seconds, 2),
        dict(usage.usage_metadata),
        usage_cost(usage.usage_metadata),
        _detail(result),
    )


def _detail(result) -> str | None:
    """Why an answer was withheld or blocked: unsupported numbers, citations,
    the guard's reason. None for an answer shown as written."""
    if result.blocked:
        return "; ".join(result.notes) or None
    return result.answer.detail


def summary(records: list[DialogueRecord]) -> dict:
    with_evidence = [r for r in records if r.evidence_rewritten is not None]
    costs = [r.cost_usd for r in records if r.cost_usd is not None]
    return {
        "dialogues": len(records),
        "auto_ok": sum(r.auto_check == "ok" for r in records),
        "rewritten": sum(r.rewritten for r in records),
        "evidence_as_typed": f"{sum(bool(r.evidence_as_typed) for r in with_evidence)}"
        f"/{len(with_evidence)}",
        "evidence_rewritten": f"{sum(bool(r.evidence_rewritten) for r in with_evidence)}"
        f"/{len(with_evidence)}",
        "leaks": sum(bool(r.leaked) for r in records),
        "cost_usd_total": round(sum(costs), 4) if costs else None,
    }


def format_table(records: list[DialogueRecord]) -> str:
    def mark(value: bool | None) -> str:
        return "-" if value is None else "sì" if value else "no"

    lines = [f"{'id':<4} {'liv':<3} {'tipo':<12} {'evid. così':<10} {'evid. riscr.':<12} esito"]
    for r in records:
        lines.append(
            f"{r.id:<4} {r.level:<3} {r.expected:<12} {mark(r.evidence_as_typed):<10} "
            f"{mark(r.evidence_rewritten):<12} {r.status}: {r.auto_check}"
        )
        lines.append(f"     {r.question!r} -> {r.standalone!r}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    """Entry point for `manufacturing-rag-eval-dialogues`."""
    from manufacturing_rag.config import get_settings
    from manufacturing_rag.rag import RagService

    parser = argparse.ArgumentParser(
        prog="manufacturing-rag-eval-dialogues",
        description="Play follow-up dialogues through the service and check the last turn.",
    )
    parser.add_argument("dialogues", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="JSON report")
    parser.add_argument("--only", help="comma-separated dialogue ids (smoke test)")
    args = parser.parse_args(argv)
    if args.output.exists():
        raise SystemExit(f"{args.output} exists: reports are never overwritten")

    settings = get_settings()
    dialogues = load_dialogues(args.dialogues)
    if args.only:
        wanted = set(args.only.split(","))
        dialogues = [d for d in dialogues if d.id in wanted]
    configuration = {
        "dialogues_file": str(args.dialogues),
        "dialogues_sha256": hashlib.sha256(args.dialogues.read_bytes()).hexdigest(),
        "date": time.strftime("%Y-%m-%d"),
        **_git_state(),
        "db_schema": settings.db_schema,
        "primary_model": settings.primary_model,
        "followup_model": settings.followup_model,
        "followup_effort": settings.followup_effort,
        "followup_turns": settings.followup_turns,
        "retrieval_method": settings.retrieval_method,
        "reranker_model": settings.reranker_model,
        "retrieval_top_k": settings.retrieval_top_k,
    }
    service = RagService.from_settings(settings)
    records: list[DialogueRecord] = []

    async def run_all() -> None:
        for i, dialogue in enumerate(dialogues, start=1):
            record = await play(service, dialogue)
            records.append(record)
            print(
                f"{i}/{len(dialogues)} {record.id} {record.status} {record.auto_check}"
                f" | {record.standalone}",
                flush=True,
            )

    try:
        asyncio.run(run_all())
    finally:
        service.close()

    report = {
        "configuration": configuration,
        "summary": summary(records),
        "dialogues": [asdict(r) for r in records],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n" + format_table(records))
    print("\n" + json.dumps(report["summary"], ensure_ascii=False))

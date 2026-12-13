# Number Check Comparison
# A development run (final question set or dialogues) in which every answer
# the model writes goes through the number check in use and, on the same
# text, through older checks:
#   - "previous": the check of another commit (default 204d091: a value with
#     a unit must be in a passage's text, whatever its unit there);
#   - "old": any number of the question or of the whole passage block,
#     header included, counts as support (before 204d091);
#   - "strict": the check in use without the exception for pieces and money.
# Answers where the check in use and an older one disagree are written down
# with the cited passages, so a person can tell whether a right answer was
# withheld; answers that pass only thanks to the exception are listed apart,
# with the passages that back them, to see whether the bare number is real
# proof or a number of another field.
#
#     manufacturing-rag-eval-number-check final eval/domande-companybrain.json \
#         --output eval/rapporti/controllo-numeri-X.json
#     manufacturing-rag-eval-number-check dialogues eval/dialoghi-companybrain.json \
#         --output eval/rapporti/controllo-numeri-dialoghi-X.json
#
# The report of the run is written as usual; the comparison goes beside it,
# in <output>-divergenze.json. The run is not changed: the check in use
# decides, the others only watch.

import argparse
import json
import subprocess
import types
from collections.abc import Callable
from datetime import date
from pathlib import Path

from manufacturing_rag.answering import generator
from manufacturing_rag.answering.verification import numbers_in, unsupported_numbers
from manufacturing_rag.retrieval.search import Passage

VERIFICATION = "src/manufacturing_rag/answering/verification.py"
Check = Callable[..., list[str]]


def check_at(revision: str) -> Check:
    """unsupported_numbers as it was at a git revision."""
    source = subprocess.run(
        ["git", "show", f"{revision}:{VERIFICATION}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    module = types.ModuleType(f"verification_{revision}")
    exec(compile(source, f"{revision}:{VERIFICATION}", "exec"), module.__dict__)
    return module.unsupported_numbers


def _old_check(text: str, chosen: list[int], passages: list[Passage], question, today) -> list:
    support = numbers_in(question)
    for n in chosen:
        support |= numbers_in(generator._passage_block(n, passages[n - 1], today))
    return sorted(numbers_in(text) - support)


class Comparison:
    """Stands in for generator._unsupported: returns what `check` returns,
    and records how the older checks judge the same answer."""

    def __init__(self, check: Check, previous: Check):
        self.check = check
        self.previous = previous
        self.checked = 0
        self.divergences: list[dict] = []
        self.only_by_exception: list[dict] = []

    def __call__(
        self, text: str, cited: set[int], passages: list[Passage], question: str, today: date
    ) -> list[str]:
        self.checked += 1
        new = self.check(text, cited, passages, question, today)
        chosen = sorted(cited)
        sources = [passages[n - 1].content for n in chosen]
        context = [question] + [
            generator._passage_header(n, passages[n - 1], today) for n in chosen
        ]
        previous = self.previous(text, sources, context)
        old = _old_check(text, chosen, passages, question, today)
        cited_passages = [
            {
                "number": n,
                "label": generator.source_label(passages[n - 1]),
                "content": passages[n - 1].content,
            }
            for n in chosen
        ]
        if bool(new) != bool(previous) or bool(new) != bool(old):
            self.divergences.append(
                {
                    "question": question,
                    "answer": text,
                    "new_check_unsupported": new,
                    "previous_check_unsupported": previous,
                    "old_check_unsupported": old,
                    "cited": cited_passages,
                }
            )
        if not new:
            strict = unsupported_numbers(text, sources, context, strict=True)
            if strict:
                self.only_by_exception.append(
                    {
                        "question": question,
                        "answer": text,
                        "backed_only_by_the_bare_number": strict,
                        "cited": cited_passages,
                    }
                )
        return new

    def report(self, previous_revision: str) -> dict:
        return {
            "previous_revision": previous_revision,
            "answers_checked": self.checked,
            "divergences": self.divergences,
            "passed_only_by_exception": self.only_by_exception,
        }


def main(argv: list[str] | None = None) -> None:
    """Entry point for `manufacturing-rag-eval-number-check`."""
    parser = argparse.ArgumentParser(
        prog="manufacturing-rag-eval-number-check",
        description="Development run comparing the number check with older ones.",
    )
    parser.add_argument("kind", choices=["final", "dialogues"])
    parser.add_argument("questions", type=Path, help="question set or dialogues file")
    parser.add_argument("--output", type=Path, required=True, help="JSON report of the run")
    parser.add_argument(
        "--compare-with", default="204d091", help="git revision of the previous check"
    )
    args, rest = parser.parse_known_args(argv)  # --limit, --only: to the run
    comparison_path = args.output.with_name(args.output.stem + "-divergenze.json")
    if comparison_path.exists():
        raise SystemExit(f"{comparison_path} exists: reports are never overwritten")

    if args.kind == "final":
        from manufacturing_rag.evaluation.final import main as run
    else:
        from manufacturing_rag.evaluation.dialogues import main as run

    comparison = Comparison(generator._unsupported, check_at(args.compare_with))
    generator._unsupported = comparison
    try:
        run([str(args.questions), "--output", str(args.output), *rest])
    finally:
        generator._unsupported = comparison.check
        comparison_path.write_text(
            json.dumps(comparison.report(args.compare_with), ensure_ascii=False, indent=1)
        )
        print(
            f"\nanswers checked: {comparison.checked}; the check in use disagrees with an "
            f"older one on {len(comparison.divergences)}; passed only thanks to the "
            f"pieces/money exception: {len(comparison.only_by_exception)}\n"
            f"details: {comparison_path}"
        )

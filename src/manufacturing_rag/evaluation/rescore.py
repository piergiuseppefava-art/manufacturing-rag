# Rescoring Saved Reports
# The automatic first check of a report (final question set or dialogues) is
# plain code: when it changes, the answers already saved can be scored again
# without asking the model anything. The saved report is never changed; the
# new scores go beside it, in <report>-ricalcolo.json, with every answer
# whose automatic check changed.
#
#     manufacturing-rag-eval-rescore eval/rapporti/X.json [more reports]

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from manufacturing_rag.evaluation import dialogues, final


def rescore(report: dict) -> dict:
    """New automatic checks and summary for a saved report."""
    configuration = report["configuration"]
    if "answers" in report:
        questions = {q.id: q for q in final.load_questions(Path(configuration["questions_file"]))}
        entries = report["answers"]
        records = []
        for entry in entries:
            cited = [final.Cited(**c) for c in entry["cited"]]
            check = final.auto_check(
                questions[entry["id"]],
                entry["status"],
                entry["answer"],
                [c.document for c in cited],
            )
            records.append(final.FinalRecord(**{**entry, "cited": cited, "auto_check": check}))
        summary = final.summary(records)
    else:
        last = {
            d.id: d.last for d in dialogues.load_dialogues(Path(configuration["dialogues_file"]))
        }
        entries = report["dialogues"]
        records = [
            dialogues.DialogueRecord(
                **{
                    **entry,
                    "auto_check": final.auto_check(
                        last[entry["id"]], entry["status"], entry["answer"], entry["cited"]
                    ),
                }
            )
            for entry in entries
        ]
        summary = dialogues.summary(records)
    changed = [
        {"id": e["id"], "before": e["auto_check"], "after": r.auto_check}
        for e, r in zip(entries, records, strict=True)
        if e["auto_check"] != r.auto_check
    ]
    return {
        "configuration": configuration,  # of the run that wrote the answers
        "rescored_with": final._git_state(),
        "summary_before": report["summary"],
        "summary": summary,
        "changed": changed,
        "records": [asdict(r) for r in records],
    }


def main(argv: list[str] | None = None) -> None:
    """Entry point for `manufacturing-rag-eval-rescore`."""
    parser = argparse.ArgumentParser(
        prog="manufacturing-rag-eval-rescore",
        description="Score saved reports again with the current automatic check.",
    )
    parser.add_argument("reports", type=Path, nargs="+")
    args = parser.parse_args(argv)
    for path in args.reports:
        output = path.with_name(path.stem + "-ricalcolo.json")
        if output.exists():
            raise SystemExit(f"{output} exists: reports are never overwritten")
        result = rescore(json.loads(path.read_text()))
        output.write_text(json.dumps(result, ensure_ascii=False, indent=1))
        before = result["summary_before"]
        after = result["summary"]
        print(
            f"{path.name}: auto_ok {_auto_ok(before)} -> {_auto_ok(after)}; "
            f"changed {[c['id'] for c in result['changed']]}\n  {output}"
        )


def _auto_ok(summary: dict):
    value = summary["auto_ok"]
    return value["auto_ok"] if isinstance(value, dict) else value

"""Saved reports scored again with the current automatic check
(evaluation/rescore.py)."""

import json
from pathlib import Path

from manufacturing_rag.evaluation.rescore import rescore

REPORTS = Path(__file__).parent.parent / "eval" / "rapporti"


def test_s32_is_scored_again_without_the_model():
    report = json.loads(
        (REPORTS / "controllo-numeri-finale-companybrain-2026-12-13.json").read_text()
    )
    report["answers"] = [a for a in report["answers"] if a["id"] in ("s32", "s49")]

    result = rescore(report)

    assert result["changed"] == [
        {"id": "s32", "before": "expected text missing: Confermata", "after": "ok"}
    ]
    assert result["summary"]["auto_ok"]["auto_ok"] == 1  # s49 stays withheld
    assert result["configuration"] == report["configuration"]


def test_dialogue_reports_are_scored_again_too():
    report = json.loads((REPORTS / "controllo-numeri-finale-dialoghi-2026-12-13.json").read_text())
    result = rescore(report)
    assert result["changed"] == []
    assert result["summary"]["auto_ok"] == 14

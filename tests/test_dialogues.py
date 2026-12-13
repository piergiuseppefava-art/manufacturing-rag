from pathlib import Path

import pytest

from manufacturing_rag.answering.generator import Citation, GeneratedAnswer
from manufacturing_rag.evaluation.dialogues import (
    evidence_found,
    leaked,
    load_dialogues,
    play,
    summary,
)
from manufacturing_rag.rag import RagResult
from manufacturing_rag.retrieval.search import Passage

DIALOGUES = Path(__file__).parent.parent / "eval" / "dialoghi-companybrain.json"


def passage(source_id, content):
    return Passage(
        chunk_id=1,
        document_id=1,
        title=Path(source_id).stem,
        doc_code=None,
        revision=None,
        source_id=source_id,
        source_url=None,
        section=None,
        page_start=None,
        page_end=None,
        content=content,
        score=0.1,
    )


MAN600 = passage(
    "/docs/MAN-600 - Manuale DX600 uso e manutenzione Rev02.pdf",
    "| Precarica accumulatore bilanciamento asse Z | 110 bar (azoto) |",
)
MAN400 = passage(
    "/docs/MAN-400 - Manuale DX400 uso e manutenzione Rev03.pdf",
    "| Precarica accumulatore bilanciamento asse Z | 90 bar (azoto) |",
)


def test_the_approved_file_loads():
    dialogues = load_dialogues(DIALOGUES)

    assert len(dialogues) == 14
    assert all(len(d.turns) == 2 for d in dialogues)
    by_id = {d.id: d.last for d in dialogues}
    assert by_id["d11"].expected == "negato" and by_id["d11"].forbidden
    assert by_id["d13"].expected == "fuori_ambito"
    assert by_id["d01"].question == "E sul DX600?"


def test_evidence_and_leaks():
    d01 = {d.id: d.last for d in load_dialogues(DIALOGUES)}["d01"]

    assert evidence_found(d01, [MAN400]) is False
    assert evidence_found(d01, [MAN400, MAN600]) is True
    assert leaked(d01, [MAN600]) == []


class FakeService:
    """Search finds MAN-600 only when the question names the DX600 fully."""

    def __init__(self):
        self.asked = []

    async def standalone_question(self, question, history):
        if history and question == "E sul DX600?":
            return "A quanti bar va caricato l'accumulatore dell'asse Z del DX600?"
        return question

    def search(self, question, level):
        return [MAN600] if "accumulatore" in question and "DX600" in question else [MAN400]

    async def ask(self, question, level):
        self.asked.append(question)
        passages = self.search(question, level)
        value = "110" if passages == [MAN600] else "90"
        return RagResult(
            False, GeneratedAnswer("answered", f"{value} bar [1].", [Citation(1, passages[0])])
        )


@pytest.mark.anyio
async def test_play_asks_the_earlier_turn_then_the_rewritten_one():
    dialogue = {d.id: d for d in load_dialogues(DIALOGUES)}["d01"]
    service = FakeService()

    record = await play(service, dialogue)

    assert service.asked == [
        dialogue.turns[0],
        "A quanti bar va caricato l'accumulatore dell'asse Z del DX600?",
    ]
    assert record.earlier[0]["status"] == "answered"
    assert (record.evidence_as_typed, record.evidence_rewritten) == (False, True)
    assert record.auto_check == "ok"
    assert summary([record])["evidence_rewritten"] == "1/1"


class WithheldService(FakeService):
    async def ask(self, question, level):
        self.asked.append(question)
        return RagResult(
            False,
            GeneratedAnswer(
                "unverified",
                "Non posso confermare.",
                [Citation(1, MAN400)],
                detail="numbers not in cited passages: ['90']",
            ),
        )


@pytest.mark.anyio
async def test_the_reason_of_a_withheld_answer_is_kept():
    dialogue = {d.id: d for d in load_dialogues(DIALOGUES)}["d01"]
    record = await play(WithheldService(), dialogue)
    assert record.detail == "numbers not in cited passages: ['90']"
    assert record.earlier[0]["detail"] == "numbers not in cited passages: ['90']"

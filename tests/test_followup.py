import pytest
from langchain_core.messages import AIMessage

from manufacturing_rag.answering.followup import (
    MAX_ANSWER_CHARS,
    FollowUpRewriter,
    clean,
    rewrite_messages,
)
from manufacturing_rag.audit import Turn

HISTORY = [
    Turn(
        "A quanti bar va caricato di azoto l'accumulatore dell'asse Z del DX400?",
        "Va caricato a 90 bar [1].",
    )
]


class FakeModel:
    def __init__(self, reply="A quanti bar va caricato l'accumulatore dell'asse Z del DX600?"):
        self.reply = reply
        self.calls = []

    async def ainvoke(self, messages):
        self.calls.append(messages)
        if isinstance(self.reply, Exception):
            raise self.reply
        return AIMessage(content=self.reply)


@pytest.mark.anyio
async def test_follow_up_is_rewritten_from_the_conversation():
    model = FakeModel()

    question = await FollowUpRewriter(model).rewrite("E sul DX600?", HISTORY)

    assert question == "A quanti bar va caricato l'accumulatore dell'asse Z del DX600?"
    prompt = model.calls[0][1].content
    assert "<question>A quanti bar va caricato di azoto" in prompt
    assert "<answer>Va caricato a 90 bar [1].</answer>" in prompt
    assert prompt.endswith("<last_question>E sul DX600?</last_question>")


@pytest.mark.anyio
async def test_without_history_no_model_is_called():
    model = FakeModel()

    assert await FollowUpRewriter(model).rewrite("E sul DX600?", []) == "E sul DX600?"
    assert model.calls == []


def test_long_answers_are_shortened_in_the_prompt():
    history = [Turn("Domanda?", "x" * (MAX_ANSWER_CHARS + 500))]

    prompt = rewrite_messages("E poi?", history)[1].content

    assert "x" * MAX_ANSWER_CHARS + " [...]</answer>" in prompt
    assert "x" * (MAX_ANSWER_CHARS + 1) not in prompt


@pytest.mark.parametrize(
    "output, expected",
    [
        ('  "Quanto pesa il DX600?"\n', "Quanto pesa il DX600?"),
        ("<last_question>Quanto pesa il DX600?</last_question>", "Quanto pesa il DX600?"),
        ("", "e il DX600?"),  # empty: the question as typed
        ("Il DX600 pesa 11.500 kg. " * 40, "e il DX600?"),  # an answer, not a question
    ],
)
def test_clean(output, expected):
    assert clean(output, "e il DX600?") == expected


def test_disabled_without_a_model(monkeypatch):
    from manufacturing_rag.config import Settings

    assert FollowUpRewriter.from_settings(Settings(followup_model="")) is None

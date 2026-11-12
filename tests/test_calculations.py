import pytest
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from manufacturing_rag.answering.calculations import (
    SECTION,
    CalculationPlanner,
    run_calculations,
)
from manufacturing_rag.config import get_settings
from manufacturing_rag.db.connection import create_pool
from manufacturing_rag.ingestion.parsing import DocumentParser
from manufacturing_rag.ingestion.pipeline import Ingestor
from manufacturing_rag.rag import RagService
from manufacturing_rag.retrieval.tables import TableInfo, readable_tables
from manufacturing_rag.security import SecurePipeline
from tests.fakes import BagOfWordsEmbedder, FakeEmbedder, WordTokenizer
from tests.test_rag import FakeGuard, RecordingGenerator

ACQUISTI = """documento,data,codice_fornitore,imponibile
ACQ-1,2025-12-02,5029,10
ACQ-2,2026-01-10,5051,20
ACQ-3,2026-02-20,5060,30
ACQ-4,2026-03-05,5029,40
ACQ-5,2026-05-31,5029,50
"""

WINTER = {"date_from": "2025-12-01", "date_to": "2026-03-01"}
SPRING = {"date_from": "2026-03-01", "date_to": "2026-06-01"}


def request(**overrides):
    return {
        "table": "acquisti",
        "operation": "count_distinct",
        "column": "codice_fornitore",
        "date_from": None,
        "date_to": None,
        "date_column": None,
        "filters": [],
    } | overrides


def planner_returning(*tool_args, name="Calculate"):
    calls = []

    def respond(messages):
        calls.append(messages)
        return AIMessage(
            content="",
            tool_calls=[
                {"name": name, "args": args, "id": f"call_{i}"} for i, args in enumerate(tool_args)
            ],
        )

    return CalculationPlanner(RunnableLambda(respond)), calls


@pytest.fixture
def purchases(conn, tmp_path):
    settings = get_settings()
    ingestor = Ingestor(
        conn,
        DocumentParser(WordTokenizer()),
        FakeEmbedder(),
        settings.doc_code_pattern,
        settings.revision_pattern,
    )
    (tmp_path / "acquisti.csv").write_text(ACQUISTI)
    ingestor.ingest(tmp_path / "acquisti.csv", [2])  # levels 2 and 3
    return conn


# === Planner ===


@pytest.mark.anyio
async def test_planner_lists_tables_and_returns_tool_arguments():
    planner, calls = planner_returning(request(**WINTER), request(**SPRING))
    table = TableInfo("acquisti", {"data": "date"}, {"data": ("2025-12-01", "2026-05-31")}, 5)

    requests = await planner.plan("Di quanto sono calati i fornitori?", [table])

    assert requests == [request(**WINTER), request(**SPRING)]
    prompt = calls[0][1].content
    assert "acquisti: 5 rows; columns: data (date, from 2025-12-01 to 2026-05-31)" in prompt
    assert "<question>Di quanto sono calati i fornitori?</question>" in prompt


@pytest.mark.anyio
async def test_planner_is_not_called_without_tables():
    planner, calls = planner_returning(request())
    assert await planner.plan("Quanti fornitori?", []) == []
    assert calls == []


@pytest.mark.anyio
async def test_planner_ignores_other_tools_and_caps_the_calls():
    other, _ = planner_returning(request(), name="drop_tables")
    assert await other.plan("x", [TableInfo("acquisti", {}, {}, 1)]) == []

    many, _ = planner_returning(*[request() for _ in range(10)])
    assert len(await many.plan("x", [TableInfo("acquisti", {}, {}, 1)])) == 4


# === Running the calculations ===


def test_results_become_sources_with_the_change_between_periods(purchases):
    tables = readable_tables(purchases, 2)
    passages, notes = run_calculations(purchases, [request(**WINTER), request(**SPRING)], 2, tables)

    assert notes == []
    assert [p.section for p in passages] == [SECTION, SECTION]
    assert passages[0].title == "acquisti" and passages[0].source_id.endswith("acquisti.csv")
    assert "-> 3 (righe considerate: 3)" in passages[0].content
    assert "-> 1 (righe considerate: 2)" in passages[1].content
    assert "Rispetto al periodo precedente: da 3 a 1: differenza -2, variazione -66,7%" in (
        passages[1].content
    )


def test_change_goes_from_earlier_to_later_whatever_the_order_asked(purchases):
    """Asked "current period, then previous" the change must still read as a drop."""
    tables = readable_tables(purchases, 2)
    passages, _ = run_calculations(purchases, [request(**SPRING), request(**WINTER)], 2, tables)

    assert "dal 2025-12-01" in passages[0].content
    assert "Rispetto al periodo precedente: da 3 a 1: differenza -2" in passages[1].content


def test_requests_that_cannot_run_are_noted_not_answered(purchases):
    tables = readable_tables(purchases, 3)
    passages, notes = run_calculations(
        purchases,
        [
            request(column="provincia"),
            request(date_from="31/02/2026"),
            request(table="margini"),
            request(operation="count_rows", column=None),
        ],
        3,
        tables,
    )
    assert len(passages) == 1 and "numero di righe" in passages[0].content
    assert len(notes) == 3
    assert all(n.startswith("calculation not run") for n in notes)


# === End to end in the service ===


@pytest.fixture
def make_service(purchases, db_uri):
    pools = []

    def make(planner):
        pool = create_pool(db_uri, max_size=2)
        pools.append(pool)
        generator = RecordingGenerator()
        service = RagService(
            SecurePipeline(FakeGuard()),
            pool,
            BagOfWordsEmbedder(),
            generator,
            planner=planner,
        )
        return service, generator

    yield make
    for pool in pools:
        pool.close()


@pytest.mark.anyio
async def test_service_puts_calculations_first_among_the_sources(make_service):
    planner, calls = planner_returning(request(**SPRING))
    service, generator = make_service(planner)

    result = await service.ask("Quanti fornitori da marzo a maggio?", 2)

    assert not result.blocked
    [sources] = generator.received
    assert sources[0].section == SECTION and "-> 1" in sources[0].content
    assert len(calls) == 1


@pytest.mark.anyio
async def test_no_planner_call_when_the_user_can_read_no_table(make_service):
    planner, calls = planner_returning(request())
    service, generator = make_service(planner)

    await service.ask("Quanti fornitori?", 1)  # the table is for levels 2 and 3

    assert calls == []
    assert all(p.section != SECTION for p in generator.received[0])


@pytest.mark.anyio
async def test_planner_failure_still_answers_from_documents(make_service):
    def broken(_messages):
        raise RuntimeError("API down")

    service, generator = make_service(CalculationPlanner(RunnableLambda(broken)))

    result = await service.ask("Quanti fornitori?", 2)

    assert not result.blocked and result.answer is not None
    assert all(p.section != SECTION for p in generator.received[0])

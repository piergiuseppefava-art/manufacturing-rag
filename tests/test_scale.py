from manufacturing_rag.evaluation.scale import (
    estimated_bytes,
    percentile,
    recall_at,
    summary_ms,
    uses_index,
)


def test_recall_is_the_share_of_the_exact_top_k_found():
    exact = list(range(10))
    assert recall_at(exact, [0, 1, 2, 3, 99, 98, 97, 96, 95, 94], 10) == 0.4
    assert recall_at(exact, exact, 10) == 1.0
    assert recall_at([], [], 10) == 1.0


def test_percentile_is_nearest_rank():
    values = list(range(1, 101))
    assert percentile(values, 95) == 95
    assert percentile([5.0], 95) == 5.0
    assert summary_ms([1.0, 2.0, 3.0]) == {"samples": 3, "p50_ms": 2.0, "p95_ms": 3.0}


def test_index_use_is_read_from_the_plan_tree():
    plan = {
        "Plan": {
            "Node Type": "Limit",
            "Plans": [{"Node Type": "Index Scan", "Index Name": "chunks_embedding_hnsw"}],
        }
    }
    assert uses_index(plan, "chunks_embedding_hnsw")
    assert not uses_index({"Plan": {"Node Type": "Seq Scan"}}, "chunks_embedding_hnsw")


def test_space_estimate_matches_the_course_measurement():
    # Course 5.2: 50,000 x 384 took 82 MB of table and 102 MB of index.
    assert 170e6 < estimated_bytes(50_000, 384) < 200e6


def test_measurement_connections_never_reuse_saved_plans(db_uri):
    """A saved plan ignores later settings: exact and HNSW would look the same."""
    from manufacturing_rag.db.connection import connect
    from manufacturing_rag.evaluation.scale import _no_saved_plans

    with connect(db_uri) as conn:
        _no_saved_plans(conn)
        for _ in range(8):
            conn.execute("select %s::int", (1,))
        assert conn.execute("select count(*) from pg_prepared_statements").fetchone() == (0,)

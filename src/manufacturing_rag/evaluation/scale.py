# Scale Inventory (course lessons 5.1 and 5.2)
# What grows when documents grow, measured instead of guessed:
#   inventory  the real index: documents, text, chunks, vector size, space of
#              tables and indexes, whether the HNSW index is used (plan), time
#              in the database apart from time seen by the client (network
#              included), exact search against HNSW on the project's own
#              questions, and five searches at the same time.
#   lab        random unit vectors in a separate schema (rag_lab_scala), in
#              groups of 1,000 / 10,000 / 50,000: exact search against HNSW
#              (m 16, ef_construction 64, ef_search 40 and 200), recall@10,
#              latency, build time and space. Each group is dropped after it
#              is measured; a group that would not fit is skipped and said so.
#
# Random vectors are a hard case for HNSW and do not stand for a real archive:
# the lab shows the trade-off, the inventory measures this project.

import argparse
import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import psycopg
from psycopg import sql

LAB_SCHEMA = "rag_lab_scala"
# The planner picks exact search whenever it costs less, which on a small index
# is always; forbidding a full scan and a sort shows whether HNSW is usable.
FORCE_HNSW = {"enable_seqscan": "off", "enable_sort": "off"}
HNSW_INDEX = "chunks_embedding_hnsw"


# === Helpers (pure) ===


def percentile(values: list[float], p: float) -> float:
    """Nearest-rank percentile, as the course reports p95."""
    ordered = sorted(values)
    rank = max(1, round(p / 100 * len(ordered) + 0.5 - 1e-9))
    return ordered[min(rank, len(ordered)) - 1]


def summary_ms(values: list[float]) -> dict:
    return {
        "samples": len(values),
        "p50_ms": round(statistics.median(values), 1),
        "p95_ms": round(percentile(values, 95), 1),
    }


def recall_at(exact: list, approximate: list, k: int) -> float:
    """Share of the exact top-k that the approximate search also returns."""
    truth = set(exact[:k])
    return len(truth & set(approximate[:k])) / len(truth) if truth else 1.0


def plan_nodes(plan: dict) -> list[dict]:
    """Every node of an EXPLAIN (FORMAT JSON) plan."""
    nodes, stack = [], [plan["Plan"]]
    while stack:
        node = stack.pop()
        nodes.append(node)
        stack.extend(node.get("Plans", []))
    return nodes


def uses_index(plan: dict, index: str) -> bool:
    return any(node.get("Index Name") == index for node in plan_nodes(plan))


def estimated_bytes(vectors: int, dimensions: int) -> int:
    """Table plus HNSW index, from the course's measured ratio (384 values:
    82 MB table and 102 MB index for 50,000 vectors, about 3.7 KB per vector)."""
    per_vector = 4 * dimensions + 8
    return int(vectors * per_vector * 2.5)


def _no_saved_plans(conn: psycopg.Connection) -> None:
    """psycopg prepares a query run 5 times, and PostgreSQL may then reuse a
    saved plan that ignores later settings: exact and HNSW runs would share
    one plan. Every measurement connection plans each query afresh."""
    conn.prepare_threshold = None


# === Inventory of the real index ===


def _sizes(conn: psycopg.Connection, schema: str) -> list[dict]:
    rows = conn.execute(
        """
        select c.relname, pg_relation_size(c.oid), pg_indexes_size(c.oid),
               coalesce(pg_total_relation_size(c.reltoastrelid), 0),
               pg_total_relation_size(c.oid)
        from pg_class c join pg_namespace n on n.oid = c.relnamespace
        where n.nspname = %s and c.relkind = 'r'
        order by pg_total_relation_size(c.oid) desc
        """,
        (schema,),
    ).fetchall()
    return [
        {"table": t, "table_bytes": h, "indexes_bytes": i, "toast_bytes": x, "total_bytes": tot}
        for t, h, i, x, tot in rows
    ]


def _index_sizes(conn: psycopg.Connection, schema: str) -> list[dict]:
    rows = conn.execute(
        """
        select i.indexrelname, i.relname, pg_relation_size(i.indexrelid), x.indexdef
        from pg_stat_user_indexes i
        join pg_indexes x on x.schemaname = i.schemaname and x.indexname = i.indexrelname
        where i.schemaname = %s order by 3 desc
        """,
        (schema,),
    ).fetchall()
    return [
        {"index": name, "table": table, "bytes": size, "hnsw": "using hnsw" in definition.lower()}
        for name, table, size, definition in rows
    ]


def _vector_rows_sql():
    """The vector part of the real search, with the same filters."""
    from manufacturing_rag.retrieval.search import _SEARCH_SQL

    start = _SEARCH_SQL.index("select c.id, c.embedding <=>")
    end = _SEARCH_SQL.index(") nearest")
    return _SEARCH_SQL[start:end]


def _explain(conn, query: str, params: dict, level: int, settings: dict | None = None) -> dict:
    from manufacturing_rag.db.connection import as_level

    with as_level(conn, level, settings):
        return conn.execute("explain (analyze, buffers, format json) " + query, params).fetchone()[
            0
        ][0]


def inventory(conninfo: str, schema: str, questions: list[str], level: int, repeats: int) -> dict:
    from manufacturing_rag.config import get_settings
    from manufacturing_rag.db.connection import as_level, connect
    from manufacturing_rag.ingestion.embeddings import build_embedder
    from manufacturing_rag.ingestion.store import vector_literal
    from manufacturing_rag.retrieval.search import _SEARCH_SQL, STOPWORDS, Retriever

    settings = get_settings()
    embedder = build_embedder(settings)
    vectors = [vector_literal(embedder.embed_query(q)) for q in questions]
    today = date.today()

    def params(question: str, vector: str) -> dict:
        return {
            "on": today,
            "query": question,
            "stopwords": STOPWORDS,
            "vector": vector,
            "user_level": level,
            "model": embedder.model_name,
            "candidates": settings.retrieval_candidates,
            "rrf_k": 60,
            "use_vector": settings.retrieval_method in ("hybrid", "vector"),
            "use_keyword": settings.retrieval_method in ("hybrid", "keyword"),
        }

    out: dict = {}
    with connect(conninfo, schema) as conn:
        _no_saved_plans(conn)
        documents = conn.execute(
            """
            select count(*) filter (where status = 'active'), count(*),
                   count(distinct mime_type) filter (where status = 'active')
            from documents
            """
        ).fetchone()
        text = conn.execute(
            """
            select count(c.id), coalesce(sum(length(c.content)), 0),
                   coalesce(sum(c.token_count), 0),
                   array_agg(distinct vector_dims(c.embedding))
            from chunks c join documents d on d.id = c.document_id
            where d.status = 'active'
            """
        ).fetchone()
        dims = text[3] or []
        out["corpus"] = {
            "active_documents": documents[0],
            "stored_versions": documents[1],
            "file_types": documents[2],
            "active_chunks": text[0],
            "characters": text[1],
            "tokens": text[2],
            "vector_dimensions": dims,
            "bytes_per_vector": [4 * d + 8 for d in dims],
            "vector_bytes": sum(4 * d + 8 for d in dims) * text[0] if len(dims) == 1 else None,
            "all_chunks": conn.execute("select count(*) from chunks").fetchone()[0],
        }
        out["space"] = {
            "database_bytes": conn.execute(
                "select pg_database_size(current_database())"
            ).fetchone()[0],
            "tables": _sizes(conn, schema),
            "indexes": _index_sizes(conn, schema),
            "pgvector": conn.execute(
                "select extversion from pg_extension where extname = 'vector'"
            ).fetchone()[0],
            "note": "vector bytes are not the RAM the service needs: the embedding and "
            "reranker models run in the application",
        }

        # Plan of the real search: is the HNSW index used?
        # The settings the service uses (Retriever.search).
        scan = {
            "hnsw.iterative_scan": "relaxed_order",
            "hnsw.ef_search": str(settings.hnsw_ef_search),
        }
        plan = _explain(conn, _SEARCH_SQL, params(questions[0], vectors[0]), level, scan)
        forced = _explain(
            conn,
            _SEARCH_SQL,
            params(questions[0], vectors[0]),
            level,
            {**scan, **FORCE_HNSW},
        )
        out["plan"] = {
            "question": questions[0],
            "hnsw_used": uses_index(plan, HNSW_INDEX),
            "execution_ms": plan["Execution Time"],
            "planning_ms": plan["Planning Time"],
            "plan": plan,
            "forced_hnsw": {
                "hnsw_used": uses_index(forced, HNSW_INDEX),
                "execution_ms": forced["Execution Time"],
            },
        }

        # Time in the database, for every question (EXPLAIN ANALYZE adds a little).
        database_ms = [
            _explain(conn, _SEARCH_SQL, params(q, v), level, scan)["Execution Time"]
            for q, v in zip(questions, vectors, strict=True)
        ]

        # Exact against HNSW (forced) on the project's own questions, same
        # filters, at the configured ef_search and at the pgvector default.
        vector_sql = _vector_rows_sql()
        k = settings.retrieval_candidates
        exact = {}
        for i, (q, v) in enumerate(zip(questions, vectors, strict=True)):
            with as_level(conn, level, {"enable_indexscan": "off"}):
                exact[i] = [r[0] for r in conn.execute(vector_sql, params(q, v))]
        comparisons = {}
        for ef in sorted({40, settings.hnsw_ef_search}):
            forced_scan = {**scan, "hnsw.ef_search": str(ef), **FORCE_HNSW}
            recalls10, recalls_k = [], []
            for i, (q, v) in enumerate(zip(questions, vectors, strict=True)):
                with as_level(conn, level, forced_scan):
                    ids = [r[0] for r in conn.execute(vector_sql, params(q, v))]
                recalls10.append(recall_at(exact[i], ids, 10))
                recalls_k.append(recall_at(exact[i], ids, k))
            comparisons[f"ef_search_{ef}"] = {
                "recall_at_10": round(statistics.fmean(recalls10), 3),
                "recall_at_candidates": round(statistics.fmean(recalls_k), 3),
                "questions_with_a_difference": sum(r < 1 for r in recalls_k),
            }
        out["exact_vs_hnsw"] = {
            # Without the index in the forced plan both sides are exact searches.
            "valid": out["plan"]["forced_hnsw"]["hnsw_used"],
            "questions": len(questions),
            "candidates": k,
            **comparisons,
        }

        # Time seen by the client, one search at a time, after a warm-up run.
        retriever = Retriever(
            conn,
            embedder,
            None,
            settings.retrieval_candidates,
            method=settings.retrieval_method,
            ef_search=settings.hnsw_ef_search,
        )
        retriever.search(questions[0], level)
        client_ms = []
        for _ in range(repeats):
            for q in questions:
                start = time.perf_counter()
                retriever.search(q, level)
                client_ms.append((time.perf_counter() - start) * 1000)
        round_trip = []
        for _ in range(20):
            start = time.perf_counter()
            conn.execute("select 1")
            round_trip.append((time.perf_counter() - start) * 1000)

    # Five searches at the same time, each on its own connection. The query
    # embedding is computed once, before, so only the database is measured.
    def one_client(offset: int) -> list[float]:
        times = []
        with connect(conninfo, schema) as conn:
            _no_saved_plans(conn)
            for i in range(len(questions)):
                j = (i + offset) % len(questions)
                start = time.perf_counter()
                with as_level(conn, level, scan):
                    conn.execute(_SEARCH_SQL, params(questions[j], vectors[j])).fetchall()
                times.append((time.perf_counter() - start) * 1000)
        return times

    with ThreadPoolExecutor(5) as pool:
        concurrent = [t for times in pool.map(one_client, range(0, 50, 10)) for t in times]

    out["times"] = {
        "level": level,
        "method": settings.retrieval_method,
        "hnsw_ef_search": settings.hnsw_ef_search,
        "database_execution": summary_ms(database_ms),
        "client_search_without_reranker": {
            **summary_ms(client_ms),
            "repeats": repeats,
            "includes": "query embedding on this computer, network, database",
        },
        "network_round_trip": summary_ms(round_trip),
        "five_at_once_database_and_network": {
            **summary_ms(concurrent),
            "clients": 5,
            "includes": "network and database; embeddings computed before",
        },
        "cache": "warm: a first search ran before measuring",
    }
    return out


# === Lab with random vectors ===


def _random_unit_vectors(count: int, dimensions: int, seed: int):
    import numpy as np

    rng = np.random.default_rng(seed)
    vectors = rng.standard_normal((count, dimensions)).astype(np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def _lab_connection(conninfo: str) -> psycopg.Connection:
    from pgvector.psycopg import register_vector

    from manufacturing_rag.db.connection import KEEPALIVES

    conn = psycopg.connect(conninfo, autocommit=True, **KEEPALIVES)
    _no_saved_plans(conn)
    # Building HNSW on 50,000 vectors takes minutes (course: 163 s); Supabase
    # stops a statement after 2 minutes by default. Only this lab connection.
    conn.execute("set statement_timeout = '20min'")
    conn.execute("create extension if not exists vector with schema extensions")
    conn.execute(sql.SQL("create schema if not exists {}").format(sql.Identifier(LAB_SCHEMA)))
    conn.execute(
        sql.SQL("set search_path = {}, extensions, public").format(sql.Identifier(LAB_SCHEMA))
    )
    register_vector(conn)
    return conn


def lab_group(
    conn: psycopg.Connection, conninfo: str, count: int, dimensions: int, queries: int
) -> dict:
    table = sql.Identifier(LAB_SCHEMA, f"vettori_{dimensions}_{count}")
    index = f"carico_hnsw_{dimensions}_{count}"
    data = _random_unit_vectors(count, dimensions, seed=42)
    probes = _random_unit_vectors(queries, dimensions, seed=4242)

    conn.execute(sql.SQL("drop table if exists {}").format(table))
    conn.execute(
        sql.SQL("create table {} (id integer primary key, embedding vector({}))").format(
            table, sql.Literal(dimensions)
        )
    )
    start = time.perf_counter()
    with conn.cursor().copy(
        sql.SQL("copy {} (id, embedding) from stdin with (format binary)").format(table)
    ) as copy:
        copy.set_types(["int4", "vector"])
        for i, vector in enumerate(data):
            copy.write_row((i, vector))
    load_s = time.perf_counter() - start
    start = time.perf_counter()
    conn.execute(
        sql.SQL(
            "create index {} on {} using hnsw (embedding vector_cosine_ops)"
            " with (m = 16, ef_construction = 64)"
        ).format(sql.Identifier(index), table)
    )
    build_s = time.perf_counter() - start
    conn.execute(sql.SQL("analyze {}").format(table))

    query = sql.SQL("select id from {} order by embedding <=> %s limit 10").format(table)

    def run(settings: dict, repeat: int) -> tuple[list[list[int]], list[float], dict]:
        """Settings for the session first, so each timed query is one round
        trip, as in the course; reset afterwards."""
        for name, value in settings.items():
            conn.execute(sql.SQL("set {} = {}").format(sql.SQL(name), sql.Literal(value)))
        try:
            results, times = [], []
            for _ in range(repeat):
                results = []
                for probe in probes:
                    start = time.perf_counter()
                    results.append([r[0] for r in conn.execute(query, (probe,))])
                    times.append((time.perf_counter() - start) * 1000)
            plan = conn.execute(
                sql.SQL("explain (analyze, format json) {}").format(query), (probes[0],)
            ).fetchone()[0][0]
        finally:
            for name in settings:
                conn.execute(sql.SQL("reset {}").format(sql.SQL(name)))
        return results, times, plan

    methods = {
        "exact": ({"enable_indexscan": "off"}, 3),
        # Index forced: on small tables the planner may prefer a full scan.
        "hnsw_ef40": ({"enable_seqscan": "off", "hnsw.ef_search": "40"}, 3),
        "hnsw_ef200": ({"enable_seqscan": "off", "hnsw.ef_search": "200"}, 1),
    }
    measured = {}
    exact_ids = None
    for name, (settings, repeat) in methods.items():
        ids, times, plan = run(settings, repeat)
        exact_ids = exact_ids or ids
        measured[name] = {
            **summary_ms(times),
            "recall_at_10": round(
                statistics.fmean(recall_at(e, a, 10) for e, a in zip(exact_ids, ids, strict=True)),
                3,
            ),
            "index_used": uses_index(plan, index),
            "database_execution_ms": round(plan["Execution Time"], 2),
        }

    def concurrent_client(offset: int) -> list[float]:
        times = []
        with _lab_connection(conninfo) as other:
            other.execute("set enable_seqscan = off")
            for i in range(len(probes)):
                start = time.perf_counter()
                other.execute(query, (probes[(i + offset) % len(probes)],)).fetchall()
                times.append((time.perf_counter() - start) * 1000)
        return times

    with ThreadPoolExecutor(5) as pool:
        concurrent = [t for times in pool.map(concurrent_client, range(5)) for t in times]

    sizes = conn.execute(
        "select pg_total_relation_size(%s::regclass) - pg_indexes_size(%s::regclass),"
        " pg_relation_size(%s::regclass)",
        (
            f"{LAB_SCHEMA}.vettori_{dimensions}_{count}",
            f"{LAB_SCHEMA}.vettori_{dimensions}_{count}",
            f"{LAB_SCHEMA}.{index}",
        ),
    ).fetchone()
    conn.execute(sql.SQL("drop table {}").format(table))
    return {
        "vectors": count,
        "dimensions": dimensions,
        "queries": queries,
        "load_s": round(load_s, 2),
        "index_build_s": round(build_s, 2),
        "table_bytes": sizes[0],
        "index_bytes": sizes[1],
        "methods": measured,
        "five_at_once_hnsw_ef40": {**summary_ms(concurrent), "clients": 5},
    }


def lab(conninfo: str, groups: list[tuple[int, int]], queries: int, limit_bytes: int) -> dict:
    results, skipped = [], []
    with _lab_connection(conninfo) as conn:
        try:
            for count, dimensions in groups:
                used = conn.execute("select pg_database_size(current_database())").fetchone()[0]
                needed = estimated_bytes(count, dimensions)
                group = {"vectors": count, "dimensions": dimensions}
                if used + needed > limit_bytes:
                    group["reason"] = (
                        f"needs about {needed // 10**6} MB; {used // 10**6} MB used, "
                        f"limit {limit_bytes // 10**6} MB"
                    )
                    skipped.append(group)
                    print(f"skipped {count} x {dimensions}: {group['reason']}", flush=True)
                    continue
                print(f"measuring {count} x {dimensions}...", flush=True)
                try:
                    results.append(lab_group(conn, conninfo, count, dimensions, queries))
                except psycopg.Error as exc:
                    group["reason"] = f"failed: {type(exc).__name__}: {exc}".strip()
                    skipped.append(group)
                    print(f"failed {count} x {dimensions}: {exc}", flush=True)
        finally:
            conn.execute(
                sql.SQL("drop schema if exists {} cascade").format(sql.Identifier(LAB_SCHEMA))
            )
    return {
        "setup": {
            "vectors": "random, unit length, seed 42; queries seed 4242",
            "hnsw": {"m": 16, "ef_construction": 64, "ef_search": [40, 200]},
            "top_k": 10,
            "repeats": {"exact": 3, "hnsw_ef40": 3, "hnsw_ef200": 1},
            "times": "client side, network included; database_execution_ms from EXPLAIN ANALYZE",
        },
        "groups": results,
        "skipped": skipped,
    }


# === Command line ===


def main(argv: list[str] | None = None) -> None:
    """Entry point for `manufacturing-rag-scale`."""
    from manufacturing_rag.config import get_settings
    from manufacturing_rag.evaluation.evidence import load_questions

    parser = argparse.ArgumentParser(
        prog="manufacturing-rag-scale",
        description="Scale inventory of the index, and exact vs HNSW lab (course 5.1, 5.2).",
    )
    parser.add_argument("what", choices=["inventory", "lab"])
    parser.add_argument("--output", type=Path, required=True, help="JSON report to write")
    parser.add_argument("--questions", type=Path, help="inventory: question JSON")
    parser.add_argument("--level", type=int, default=3, help="inventory: access level")
    parser.add_argument("--repeats", type=int, default=3, help="inventory: client repeats")
    parser.add_argument(
        "--groups",
        default="1000x384,10000x384,50000x384,1000x1024,10000x1024,50000x1024",
        help="lab: vectors x dimensions, comma separated",
    )
    parser.add_argument("--queries", type=int, default=10, help="lab: queries per group")
    parser.add_argument(
        "--limit-mb", type=int, default=400, help="lab: skip a group above this database size"
    )
    args = parser.parse_args(argv)
    if args.output.exists():
        raise SystemExit(f"{args.output} exists: reports are never overwritten")

    settings = get_settings()
    if settings.supabase_db_url is None:
        raise SystemExit("SUPABASE_DB_URL is not set")
    conninfo = settings.supabase_db_url.get_secret_value()
    started = time.strftime("%Y-%m-%d %H:%M")
    if args.what == "inventory":
        if args.questions is None:
            raise SystemExit("inventory needs --questions")
        questions = [q.question for q in load_questions(args.questions, None)]
        report = inventory(conninfo, settings.db_schema, questions, args.level, args.repeats)
        report["schema"] = settings.db_schema
    else:
        groups = [tuple(int(x) for x in g.split("x")) for g in args.groups.split(",")]
        report = lab(conninfo, groups, args.queries, args.limit_mb * 10**6)
    report["run"] = started
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str) + "\n")
    print(
        json.dumps({k: v for k, v in report.items() if k != "plan"}, indent=1, default=str)[:6000]
    )
    print(f"\nReport: {args.output}")

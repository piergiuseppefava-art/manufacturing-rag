# Audit Log
# Who asked what, what they were told and from which documents: the
# traceability a quality system expects. Personal data is masked before
# anything is written, since the log is kept for a long time.

import argparse
from dataclasses import dataclass, field

import psycopg
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from manufacturing_rag.security import PIIDetector


@dataclass(frozen=True)
class AuditEntry:
    reference: str
    user_id: str
    user_level: int
    question: str
    status: str
    answer: str | None = None
    sources: list[dict] = field(default_factory=list)
    model_used: str | None = None
    cached: bool = False
    latency_ms: float | None = None
    detail: str | None = None
    thread_id: str | None = None
    interpreted_as: str | None = None  # the question as understood, when rewritten


@dataclass(frozen=True)
class Turn:
    """An earlier exchange of a conversation, as the audit log keeps it."""

    question: str
    answer: str


class AuditLog:
    def __init__(self, pool: ConnectionPool):
        self.pool = pool
        self.detector = PIIDetector()

    def record(self, entry: AuditEntry) -> None:
        mask = self.detector.mask
        with self.pool.connection() as conn:
            conn.execute(
                """
                insert into query_log (reference, user_id, user_level, question, status,
                                       answer, sources, model_used, cached, latency_ms, detail,
                                       thread_id, interpreted_as)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    entry.reference,
                    entry.user_id,
                    entry.user_level,
                    mask(entry.question),
                    entry.status,
                    mask(entry.answer) if entry.answer else None,
                    Jsonb(entry.sources),
                    entry.model_used,
                    entry.cached,
                    round(entry.latency_ms) if entry.latency_ms is not None else None,
                    mask(entry.detail) if entry.detail else None,
                    entry.thread_id,
                    mask(entry.interpreted_as) if entry.interpreted_as else None,
                ),
            )

    def recent_turns(self, user_id: str, thread_id: str, limit: int) -> list[Turn]:
        """The last `limit` answered turns of one conversation, oldest first.

        Only the user's own turns: a thread id guessed or copied from someone
        else, perhaps of a higher access level, returns nothing. Blocked and
        failed turns are left out, so a question the guard stopped is never
        fed back. A turn counts by what was understood, when it was rewritten.
        """
        with self.pool.connection() as conn:
            rows = conn.execute(
                """
                select coalesce(interpreted_as, question), answer
                from query_log
                where user_id = %s and thread_id = %s
                  and status in ('answered', 'not_found') and answer is not null
                order by asked_at desc, id desc
                limit %s
                """,
                (user_id, thread_id, limit),
            ).fetchall()
        return [Turn(question, answer) for question, answer in reversed(rows)]


def purge(conn: psycopg.Connection, retention_days: int) -> int:
    """Delete entries older than the retention period; returns how many."""
    return conn.execute(
        "delete from query_log where asked_at < now() - make_interval(days => %s)",
        (retention_days,),
    ).rowcount


def recent(conn: psycopg.Connection, limit: int = 20, reference: str | None = None) -> list[tuple]:
    return conn.execute(
        """
        select reference, asked_at, user_id, user_level, status, question, answer, sources, detail
        from query_log
        where %(reference)s::text is null or reference = %(reference)s
        order by asked_at desc
        limit %(limit)s
        """,
        {"reference": reference, "limit": limit},
    ).fetchall()


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `manufacturing-rag-audit` script."""
    from manufacturing_rag.config import get_settings
    from manufacturing_rag.db.connection import connect

    settings = get_settings()
    parser = argparse.ArgumentParser(
        prog="manufacturing-rag-audit", description="Read or purge the audit log."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    show = commands.add_parser("show", help="latest questions, or one by reference")
    show.add_argument("--reference")
    show.add_argument("--limit", type=int, default=20)
    purge_cmd = commands.add_parser("purge", help="delete entries past the retention period")
    purge_cmd.add_argument("--days", type=int, default=settings.audit_retention_days)
    args = parser.parse_args(argv)

    if settings.supabase_db_url is None:
        raise SystemExit("SUPABASE_DB_URL is not set")
    with connect(settings.supabase_db_url.get_secret_value(), settings.db_schema) as conn:
        if args.command == "purge":
            print(f"Deleted {purge(conn, args.days)} entries older than {args.days} days")
            return
        for (
            reference,
            asked_at,
            user_id,
            level,
            status,
            question,
            answer,
            sources,
            detail,
        ) in recent(conn, args.limit, args.reference):
            print(f"[{reference}] {asked_at:%Y-%m-%d %H:%M} user={user_id} level={level} {status}")
            print(f"  Q: {question}")
            if answer:
                print(f"  A: {answer}")
            for source in sources:
                print(
                    f"  [{source.get('number')}] {source.get('doc_code') or source.get('title')} "
                    f"rev. {source.get('revision')} p. {source.get('page_start')} "
                    f"({source.get('file')})"
                )
            if detail:
                print(f"  detail: {detail}")

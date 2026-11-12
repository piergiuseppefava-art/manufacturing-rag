# User Access Management
# Assigns access levels to users who already have a Supabase login (invited
# from the Supabase dashboard). Every change is written to rag.access_log.

import argparse
import getpass

import psycopg


class UnknownUser(Exception):
    pass


def _user_id(conn: psycopg.Connection, email: str) -> str:
    row = conn.execute(
        "select id from auth.users where lower(email) = lower(%s)", (email,)
    ).fetchone()
    if row is None:
        raise UnknownUser(
            f"no login for {email}: invite the user from the Supabase dashboard first"
        )
    return str(row[0])


def grant(conn: psycopg.Connection, email: str, level: int, changed_by: str) -> None:
    if level not in (1, 2, 3):
        raise ValueError("level must be 1, 2 or 3")
    with conn.transaction():
        user_id = _user_id(conn, email)
        conn.execute(
            """
            insert into user_access (user_id, level, granted_by) values (%s, %s, %s)
            on conflict (user_id) do update
                set level = excluded.level, granted_by = excluded.granted_by,
                    granted_at = now()
            """,
            (user_id, level, changed_by),
        )
        conn.execute(
            "insert into access_log (user_id, email, level, changed_by) values (%s, %s, %s, %s)",
            (user_id, email, level, changed_by),
        )


def revoke(conn: psycopg.Connection, email: str, changed_by: str) -> bool:
    """False if the user had no access to revoke."""
    with conn.transaction():
        user_id = _user_id(conn, email)
        deleted = conn.execute("delete from user_access where user_id = %s", (user_id,)).rowcount
        if deleted:
            conn.execute(
                "insert into access_log (user_id, email, level, changed_by)"
                " values (%s, %s, null, %s)",
                (user_id, email, changed_by),
            )
    return bool(deleted)


def list_users(conn: psycopg.Connection) -> list[tuple[str, int | None, str | None]]:
    """(email, level or None, granted_by) for every login."""
    return conn.execute(
        """
        select u.email, a.level, a.granted_by
        from auth.users u left join user_access a on a.user_id = u.id
        order by a.level nulls last, u.email
        """
    ).fetchall()


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `manufacturing-rag-users` script."""
    from manufacturing_rag.config import get_settings
    from manufacturing_rag.db.connection import connect

    parser = argparse.ArgumentParser(
        prog="manufacturing-rag-users", description="Manage users' access levels."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    grant_cmd = commands.add_parser("grant", help="assign level 1, 2 or 3 to a user")
    grant_cmd.add_argument("email")
    grant_cmd.add_argument("level", type=int, choices=(1, 2, 3))
    revoke_cmd = commands.add_parser("revoke", help="remove a user's access")
    revoke_cmd.add_argument("email")
    commands.add_parser("list", help="show every login and its level")
    args = parser.parse_args(argv)

    settings = get_settings()
    if settings.supabase_db_url is None:
        raise SystemExit("SUPABASE_DB_URL is not set")
    changed_by = getpass.getuser()

    with connect(settings.supabase_db_url.get_secret_value(), settings.db_schema) as conn:
        try:
            if args.command == "grant":
                grant(conn, args.email, args.level, changed_by)
                print(
                    f"{args.email}: level {args.level} (effective within "
                    f"{settings.access_cache_seconds:.0f}s)"
                )
            elif args.command == "revoke":
                if revoke(conn, args.email, changed_by):
                    print(
                        f"{args.email}: access revoked (effective within "
                        f"{settings.access_cache_seconds:.0f}s)"
                    )
                else:
                    print(f"{args.email} had no access")
            else:
                for email, level, granted_by in list_users(conn):
                    print(
                        f"{level or '-':<3} {email}"
                        + (f"  (by {granted_by})" if granted_by else "")
                    )
        except UnknownUser as exc:
            raise SystemExit(str(exc)) from None

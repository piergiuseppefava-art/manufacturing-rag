import psycopg
import pytest

from manufacturing_rag.users import UnknownUser, grant, list_users, revoke

MARIO = "11111111-0000-4000-8000-000000000001"
ANNA = "22222222-0000-4000-8000-000000000002"


@pytest.fixture
def logins(conn):
    """The minimal part of Supabase's auth.users this code reads."""
    conn.execute("create schema auth")
    conn.execute("create table auth.users (id uuid primary key, email text)")
    conn.execute(
        "insert into auth.users values (%s, 'mario.rossi@azienda.it'), (%s, 'anna@azienda.it')",
        (MARIO, ANNA),
    )
    return conn


def level(conn, user_id):
    row = conn.execute("select level from user_access where user_id = %s", (user_id,)).fetchone()
    return row[0] if row else None


def log(conn):
    return conn.execute("select email, level, changed_by from access_log order by id").fetchall()


def test_grant_assigns_level_and_logs_it(logins):
    grant(logins, "Mario.Rossi@azienda.it", 2, "admin")

    assert level(logins, MARIO) == 2
    assert log(logins) == [("Mario.Rossi@azienda.it", 2, "admin")]


def test_grant_again_changes_the_level(logins):
    grant(logins, "anna@azienda.it", 1, "admin")
    grant(logins, "anna@azienda.it", 3, "capo-reparto")

    assert level(logins, ANNA) == 3
    assert [row[1] for row in log(logins)] == [1, 3]


def test_revoke_removes_access_and_logs_it(logins):
    grant(logins, "anna@azienda.it", 1, "admin")

    assert revoke(logins, "anna@azienda.it", "admin") is True
    assert level(logins, ANNA) is None
    assert log(logins)[-1] == ("anna@azienda.it", None, "admin")


def test_revoke_without_access(logins):
    assert revoke(logins, "anna@azienda.it", "admin") is False
    assert log(logins) == []


def test_unknown_email_must_be_invited_first(logins):
    with pytest.raises(UnknownUser, match="invite the user"):
        grant(logins, "nuovo@azienda.it", 1, "admin")


@pytest.mark.parametrize("bad_level", [0, 4])
def test_invalid_level(logins, bad_level):
    with pytest.raises(ValueError):
        grant(logins, "anna@azienda.it", bad_level, "admin")


def test_database_also_rejects_invalid_levels(logins):
    with pytest.raises(psycopg.errors.CheckViolation):
        logins.execute(
            "insert into user_access (user_id, level, granted_by) values (%s, 4, 'x')", (ANNA,)
        )


def test_list_users_shows_logins_without_access_too(logins):
    grant(logins, "mario.rossi@azienda.it", 2, "admin")

    assert list_users(logins) == [
        ("mario.rossi@azienda.it", 2, "admin"),
        ("anna@azienda.it", None, None),
    ]


def test_access_tables_have_rls(conn):
    rows = conn.execute(
        "select relname, relrowsecurity from pg_class where relnamespace = 'rag'::regnamespace"
        " and relname in ('user_access', 'access_log') order by relname"
    ).fetchall()
    assert rows == [("access_log", True), ("user_access", True)]

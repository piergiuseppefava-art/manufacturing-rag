import base64
import hashlib
import hmac
import json
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from pydantic import ValidationError

from manufacturing_rag import main
from manufacturing_rag.auth import AccessLevels, Authenticator, TokenVerifier, supabase_url
from manufacturing_rag.cache import ResponseCache
from manufacturing_rag.config import Settings
from manufacturing_rag.db.connection import create_pool
from tests.test_api import FakeRag

ISSUER = "https://abcd1234.supabase.co/auth/v1"
PROJECT_KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())


class FakeJWKS:
    """Serves the project's public key, as Supabase's JWKS endpoint would."""

    def __init__(self, error=None):
        self.error = error

    def get_signing_key_from_jwt(self, token):
        if self.error:
            raise self.error
        return SimpleNamespace(key=PROJECT_KEY.public_key())


def token(key=PROJECT_KEY, algorithm="ES256", **overrides):
    now = int(time.time())
    claims = {
        "sub": "user-1",
        "email": "mario@azienda.it",
        "aud": "authenticated",
        "iss": ISSUER,
        "iat": now,
        "exp": now + 3600,
    } | overrides
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, key, algorithm=algorithm, headers={"kid": "k1"})


def verifier(**kwargs):
    return TokenVerifier(ISSUER, FakeJWKS(**kwargs))


# === Token verification ===


def test_valid_token():
    claims = verifier().verify(token())
    assert (claims["sub"], claims["email"]) == ("user-1", "mario@azienda.it")


@pytest.mark.parametrize(
    "bad_token",
    [
        pytest.param(lambda: token(exp=int(time.time()) - 120), id="expired"),
        pytest.param(lambda: token(key=OTHER_KEY), id="signed by another key"),
        pytest.param(lambda: token(iss="https://other.supabase.co/auth/v1"), id="other project"),
        pytest.param(lambda: token(aud="anon"), id="not a logged-in user"),
        pytest.param(lambda: token(sub=None), id="no subject"),
        pytest.param(lambda: token(exp=None), id="no expiry"),
        pytest.param(lambda: "not.a.token", id="garbage"),
    ],
)
def test_invalid_tokens_are_rejected(bad_token):
    with pytest.raises(jwt.PyJWTError):
        verifier().verify(bad_token())


def test_symmetric_algorithm_is_rejected():
    # Algorithm confusion: an HS256 token "signed" with the project's public
    # key as HMAC secret. Built by hand: PyJWT refuses to create one.
    public_pem = PROJECT_KEY.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )

    def b64(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

    now = int(time.time())
    header = b64(json.dumps({"alg": "HS256", "typ": "JWT", "kid": "k1"}).encode())
    payload = b64(
        json.dumps(
            {"sub": "attacker", "aud": "authenticated", "iss": ISSUER, "iat": now, "exp": now + 60}
        ).encode()
    )
    signature = b64(hmac.new(public_pem, f"{header}.{payload}".encode(), hashlib.sha256).digest())

    with pytest.raises(jwt.PyJWTError):
        verifier().verify(f"{header}.{payload}.{signature}")


# === Supabase URL ===


@pytest.mark.parametrize(
    "db_url, expected",
    [
        (
            "postgresql://postgres.abcd1234:pw@aws-0-eu-central-1.pooler.supabase.com:5432/postgres",
            "https://abcd1234.supabase.co",
        ),
        (
            "postgresql://postgres:pw@db.abcd1234.supabase.co:5432/postgres",
            "https://abcd1234.supabase.co",
        ),
        ("postgresql://user:pw@localhost:5432/db", None),
    ],
)
def test_supabase_url_from_database_url(db_url, expected):
    settings = Settings(
        anthropic_api_key="a", openai_api_key="o", supabase_db_url=db_url, supabase_url=None
    )
    assert supabase_url(settings) == expected


def test_explicit_supabase_url_wins():
    settings = Settings(
        anthropic_api_key="a", openai_api_key="o", supabase_url="https://custom.example.com/"
    )
    assert supabase_url(settings) == "https://custom.example.com"


# === Access levels ===


@pytest.fixture
def levels(conn, db_uri):
    pool = create_pool(db_uri, max_size=1)
    yield AccessLevels(pool, ttl_seconds=60)
    pool.close()


USER_ID = "8d3c1a2e-0000-4000-8000-000000000001"


def test_level_is_read_from_the_database(conn, levels):
    conn.execute(
        "insert into user_access (user_id, level, granted_by) values (%s, 2, 'admin')", (USER_ID,)
    )
    assert levels.level_of(USER_ID) == 2


def test_user_without_level_has_none(levels):
    assert levels.level_of(USER_ID) is None


def test_revocation_applies_when_the_cache_expires(conn, levels, monkeypatch):
    conn.execute(
        "insert into user_access (user_id, level, granted_by) values (%s, 2, 'admin')", (USER_ID,)
    )
    now = [1000.0]
    monkeypatch.setattr("manufacturing_rag.auth.time.monotonic", lambda: now[0])
    assert levels.level_of(USER_ID) == 2

    conn.execute("delete from user_access where user_id = %s", (USER_ID,))
    assert levels.level_of(USER_ID) == 2  # still cached
    now[0] += 61
    assert levels.level_of(USER_ID) is None


# === API ===


class FakeLevels:
    def __init__(self, levels):
        self.levels = levels

    def level_of(self, user_id):
        return self.levels.get(user_id)


@pytest.fixture
def api(monkeypatch):
    rag = FakeRag()
    monkeypatch.setattr(main, "build_rag_service", lambda settings: rag)
    monkeypatch.setattr(
        main,
        "build_authenticator",
        lambda settings, rag: Authenticator(verifier(), FakeLevels({"user-1": 1, "user-2": 2})),
    )
    monkeypatch.setattr(main, "build_audit_log", lambda rag: None)
    monkeypatch.setattr(main, "cache", ResponseCache(ttl_seconds=60))
    main.app.dependency_overrides.clear()
    main.limiter.reset()
    with TestClient(main.app) as client:
        yield client, rag


def ask(client, bearer=None, message="Coppia M10?"):
    headers = {"Authorization": f"Bearer {bearer}"} if bearer else {}
    return client.post("/chat", json={"message": message}, headers=headers)


def test_level_comes_from_the_logged_in_user(api):
    client, rag = api
    assert ask(client, token(sub="user-2")).status_code == 200
    assert rag.calls == [("Coppia M10?", 2)]


def test_request_without_token_is_refused(api):
    client, rag = api
    response = ask(client)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert rag.calls == []


def test_invalid_token_is_refused(api):
    client, rag = api
    assert ask(client, token(key=OTHER_KEY)).status_code == 401
    assert rag.calls == []


def test_user_without_level_is_forbidden(api):
    client, rag = api
    response = ask(client, token(sub="user-without-level"))
    assert response.status_code == 403
    assert rag.calls == []


def test_unreachable_signing_keys_is_unavailable_not_unauthorized(api, monkeypatch):
    client, _ = api
    monkeypatch.setattr(
        main.app.state,
        "authenticator",
        Authenticator(verifier(error=jwt.PyJWKClientConnectionError("timeout")), FakeLevels({})),
    )
    assert ask(client, token()).status_code == 503


def test_dev_level_only_in_development_without_token(api, monkeypatch):
    client, rag = api
    monkeypatch.setattr(main.settings, "dev_user_level", 3)
    monkeypatch.setattr(main.settings, "app_env", "production")
    assert ask(client).status_code == 401
    monkeypatch.setattr(main.settings, "app_env", "test")
    assert ask(client).status_code == 401
    monkeypatch.setattr(main.settings, "app_env", "development")
    assert ask(client).status_code == 200
    assert rag.calls == [("Coppia M10?", 3)]


def test_token_wins_over_dev_level(api, monkeypatch):
    client, rag = api
    monkeypatch.setattr(main.settings, "app_env", "development")
    monkeypatch.setattr(main.settings, "dev_user_level", 3)
    ask(client, token(sub="user-1"))
    assert rag.calls == [("Coppia M10?", 1)]


def test_rate_limit_is_per_user(api):
    client, _ = api
    first = [ask(client, token(sub="user-1"), f"D{i}").status_code for i in range(6)]
    other = ask(client, token(sub="user-2"), "D0").status_code
    assert first == [200] * 5 + [429]
    assert other == 200  # same IP address, different user


def test_app_env_defaults_to_production():
    assert Settings.model_fields["app_env"].default == "production"


@pytest.mark.parametrize("value", ["development", "test", "production"])
def test_app_env_accepts_the_three_environments(value):
    assert Settings(_env_file=None, app_env=value).app_env == value


@pytest.mark.parametrize("value", ["prod", "Production", "staging", "dev", "", " production"])
def test_any_other_app_env_stops_the_start(value):
    """A typo must not start a server whose checks for production (role,
    /docs, HSTS) are silently off."""
    with pytest.raises(ValidationError, match="APP_ENV must be development, test or production"):
        Settings(_env_file=None, app_env=value)

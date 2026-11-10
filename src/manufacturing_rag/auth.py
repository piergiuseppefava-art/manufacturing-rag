# Authentication
# Users log in to Supabase Auth from the web app, which sends the access
# token with each request. This API only verifies the token with the
# project's public keys and looks up the user's level in rag.user_access.

import re
import threading
import time
from dataclasses import dataclass

import jwt
from psycopg_pool import ConnectionPool

from manufacturing_rag.config import Settings

# Asymmetric only: accepting HS256 would let anyone who knows a public key
# forge tokens (algorithm confusion).
ALGORITHMS = ["ES256", "RS256"]
AUDIENCE = "authenticated"


@dataclass(frozen=True)
class User:
    id: str
    email: str | None
    level: int


def supabase_url(settings: Settings) -> str | None:
    """SUPABASE_URL, or the project URL derived from SUPABASE_DB_URL."""
    if settings.supabase_url:
        return settings.supabase_url.rstrip("/")
    if settings.supabase_db_url is None:
        return None
    url = settings.supabase_db_url.get_secret_value()
    # Pooler: postgres.<ref>@...pooler.supabase.com; direct: @db.<ref>.supabase.co
    match = re.search(r"//postgres\.([a-z0-9]+)[:@]", url) or re.search(
        r"@db\.([a-z0-9]+)\.supabase\.co", url
    )
    return f"https://{match.group(1)}.supabase.co" if match else None


class TokenVerifier:
    def __init__(self, issuer: str, jwks_client=None):
        self.issuer = issuer
        # Public keys are fetched once and cached; a new key id triggers a refetch.
        self._jwks = jwks_client or jwt.PyJWKClient(
            f"{issuer}/.well-known/jwks.json", cache_keys=True, timeout=10
        )

    def verify(self, token: str) -> dict:
        """Claims of a valid token.

        Raises jwt.PyJWKClientConnectionError if the keys cannot be fetched,
        and another jwt.PyJWTError for any invalid token.
        """
        key = self._jwks.get_signing_key_from_jwt(token).key
        return jwt.decode(
            token,
            key,
            algorithms=ALGORITHMS,
            audience=AUDIENCE,
            issuer=self.issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
            leeway=30,  # clock skew between servers
        )


class AccessLevels:
    """Users' levels, cached briefly: a revocation applies within `ttl_seconds`."""

    def __init__(self, pool: ConnectionPool, ttl_seconds: float = 60):
        self.pool = pool
        self.ttl = ttl_seconds
        self._cache: dict[str, tuple[int | None, float]] = {}
        self._lock = threading.Lock()

    def level_of(self, user_id: str) -> int | None:
        now = time.monotonic()
        with self._lock:
            cached = self._cache.get(user_id)
            if cached and cached[1] > now:
                return cached[0]
        with self.pool.connection() as conn:
            row = conn.execute(
                "select level from user_access where user_id = %s", (user_id,)
            ).fetchone()
        level = row[0] if row else None
        with self._lock:
            self._cache[user_id] = (level, now + self.ttl)
        return level


@dataclass(frozen=True)
class Authenticator:
    verifier: TokenVerifier
    levels: AccessLevels

    def authenticate(self, token: str) -> User | None:
        """The user behind a valid token; None if they have no level.

        Raises jwt.PyJWTError subclasses, see TokenVerifier.verify.
        """
        claims = self.verifier.verify(token)
        level = self.levels.level_of(claims["sub"])
        if level is None:
            return None
        return User(claims["sub"], claims.get("email"), level)

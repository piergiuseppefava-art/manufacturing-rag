import hashlib
import json
import logging
import time
from collections import OrderedDict
from typing import Any

logger = logging.getLogger(__name__)


def _make_key(query: str) -> str:
    """Cache key of the normalized query."""
    normalized = query.lower().strip()
    return hashlib.sha256(normalized.encode()).hexdigest()


class ResponseCache:
    """
    In-memory response cache with TTL (time-to-live) and a size limit: past
    `max_entries`, the least recently used answer is dropped.

    Lives in one process. With several processes or instances, set
    REDIS_URL so they share RedisResponseCache instead.
    """

    def __init__(self, ttl_seconds: int = 300, max_entries: int = 1000):
        self.ttl = ttl_seconds
        self.max_entries = max_entries
        self._cache: OrderedDict[str, dict] = OrderedDict()
        self._hits = 0
        self._misses = 0

    def get(self, query: str) -> Any | None:
        """
        Get cached response if it exists and hasn't expired.
        Returns None on cache miss.
        """
        key = _make_key(query)
        entry = self._cache.get(key)
        if entry is not None:
            if time.time() - entry["timestamp"] < self.ttl:
                self._cache.move_to_end(key)  # most recently used
                self._hits += 1
                return entry["response"]
            # Expired - remove it
            del self._cache[key]
        self._misses += 1
        return None

    def set(self, query: str, response: Any) -> None:
        """Store a response for the given query."""
        key = _make_key(query)
        self._cache[key] = {"response": response, "timestamp": time.time()}
        self._cache.move_to_end(key)
        while len(self._cache) > self.max_entries:
            self._cache.popitem(last=False)  # least recently used

    def __len__(self) -> int:
        return len(self._cache)

    @property
    def hit_rate(self) -> float:
        """Fraction of lookups served from cache (0.0 if no lookups yet)."""
        total = self._hits + self._misses
        return self._hits / total if total else 0.0


class RedisResponseCache:
    """The same cache in Redis, shared by every process and instance.

    Values must be JSON. Entries expire after `ttl_seconds`; how many are
    kept is Redis's own memory limit (maxmemory with an LRU policy). A Redis
    failure is logged and counts as a miss: the cache never stops an answer.
    Calls are synchronous, with short timeouts: a lookup on a reachable
    Redis takes well under a millisecond.
    """

    PREFIX = "manufacturing-rag:answer:"

    def __init__(self, client, ttl_seconds: int = 300):
        """`client`: a redis.Redis (or compatible) instance."""
        self.client = client
        self.ttl = ttl_seconds

    @classmethod
    def from_url(cls, url: str, ttl_seconds: int = 300) -> "RedisResponseCache":
        import redis  # only needed when REDIS_URL is set

        # Short timeouts: an unreachable Redis must cost a request little.
        client = redis.Redis.from_url(url, socket_timeout=0.5, socket_connect_timeout=0.5)
        return cls(client, ttl_seconds)

    def get(self, query: str) -> Any | None:
        try:
            raw = self.client.get(self.PREFIX + _make_key(query))
        except Exception as exc:  # noqa: BLE001 - a miss, never an error
            logger.warning(f"answer cache unavailable: {exc}")
            return None
        return None if raw is None else json.loads(raw)

    def set(self, query: str, response: Any) -> None:
        try:
            self.client.set(self.PREFIX + _make_key(query), json.dumps(response), ex=self.ttl)
        except Exception as exc:  # noqa: BLE001 - the answer is still returned
            logger.warning(f"answer cache unavailable: {exc}")


def build_cache(
    redis_url: str | None, ttl_seconds: int = 300, max_entries: int = 1000
) -> ResponseCache | RedisResponseCache:
    """Redis when a URL is given, otherwise the in-memory cache."""
    if redis_url:
        return RedisResponseCache.from_url(redis_url, ttl_seconds)
    return ResponseCache(ttl_seconds, max_entries)

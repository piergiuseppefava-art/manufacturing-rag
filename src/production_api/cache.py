import hashlib
import time
from collections import OrderedDict
from typing import Any, Optional


class ResponseCache:
    """
    In-memory response cache with TTL (time-to-live) and a size limit: past
    `max_entries`, the least recently used answer is dropped.

    Lives in one process. With several server instances, replace it with
    Redis so they share it.
    """

    def __init__(self, ttl_seconds: int = 300, max_entries: int = 1000):
        self.ttl = ttl_seconds
        self.max_entries = max_entries
        self._cache: OrderedDict[str, dict] = OrderedDict()
        self._hits = 0
        self._misses = 0

    def _make_key(self, query: str) -> str:
        """Create a cache key from the normalized query."""
        normalized = query.lower().strip()
        return hashlib.sha256(normalized.encode()).hexdigest()

    def get(self, query: str) -> Optional[Any]:
        """
        Get cached response if it exists and hasn't expired.
        Returns None on cache miss.
        """
        key = self._make_key(query)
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
        key = self._make_key(query)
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

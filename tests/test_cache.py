import fakeredis
import redis

from manufacturing_rag.cache import RedisResponseCache, ResponseCache, build_cache


def test_miss_returns_none():
    cache = ResponseCache(ttl_seconds=60)
    assert cache.get("domanda") is None


def test_set_then_get():
    cache = ResponseCache(ttl_seconds=60)
    cache.set("Qual è la coppia di serraggio?", "25 Nm")
    assert cache.get("Qual è la coppia di serraggio?") == "25 Nm"


def test_key_ignores_case_and_surrounding_whitespace():
    cache = ResponseCache(ttl_seconds=60)
    cache.set("  Domanda  ", "risposta")
    assert cache.get("domanda") == "risposta"


def test_entry_expires_after_ttl(monkeypatch):
    now = 1000.0
    monkeypatch.setattr("manufacturing_rag.cache.time.time", lambda: now)
    cache = ResponseCache(ttl_seconds=60)
    cache.set("domanda", "risposta")

    now = 1061.0
    assert cache.get("domanda") is None
    assert cache._cache == {}


def test_hit_rate():
    cache = ResponseCache(ttl_seconds=60)
    assert cache.hit_rate == 0.0
    cache.set("a", "1")
    cache.get("a")
    cache.get("b")
    assert cache.hit_rate == 0.5


def test_least_recently_used_entry_is_dropped_past_the_limit():
    cache = ResponseCache(ttl_seconds=60, max_entries=2)
    cache.set("a", "1")
    cache.set("b", "2")
    cache.get("a")  # "a" is now more recent than "b"
    cache.set("c", "3")

    assert len(cache) == 2
    assert cache.get("b") is None
    assert (cache.get("a"), cache.get("c")) == ("1", "3")


def test_setting_an_existing_key_does_not_grow_the_cache():
    cache = ResponseCache(ttl_seconds=60, max_entries=2)
    cache.set("a", "1")
    cache.set("a", "2")
    assert len(cache) == 1 and cache.get("a") == "2"


# === Redis ===


def redis_cache(server=None, ttl_seconds=60):
    return RedisResponseCache(fakeredis.FakeRedis(server=server), ttl_seconds)


def test_redis_set_then_get_round_trips_json():
    cache = redis_cache()
    answer = {"response": "49 Nm [1].", "sources": [{"number": 1, "doc_code": "SOP-012"}]}
    cache.set("Coppia M10?", answer)
    assert cache.get(" coppia m10? ") == answer


def test_redis_cache_is_shared_between_processes():
    server = fakeredis.FakeServer()
    redis_cache(server).set("domanda", {"response": "risposta"})
    assert redis_cache(server).get("domanda") == {"response": "risposta"}


def test_redis_entries_expire_with_the_ttl():
    client = fakeredis.FakeRedis()
    RedisResponseCache(client, ttl_seconds=60).set("domanda", {"response": "r"})
    (key,) = client.keys("manufacturing-rag:answer:*")
    assert 0 < client.ttl(key) <= 60


class DownRedis:
    def get(self, key):
        raise redis.ConnectionError("unreachable")

    def set(self, key, value, ex=None):
        raise redis.ConnectionError("unreachable")


def test_unreachable_redis_is_a_miss_not_an_error():
    cache = RedisResponseCache(DownRedis())
    cache.set("domanda", {"response": "r"})
    assert cache.get("domanda") is None


def test_build_cache_picks_the_backend():
    assert isinstance(build_cache(None), ResponseCache)
    assert isinstance(build_cache("redis://localhost:6379/0"), RedisResponseCache)

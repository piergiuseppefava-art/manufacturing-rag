from production_api.cache import ResponseCache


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
    monkeypatch.setattr("production_api.cache.time.time", lambda: now)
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

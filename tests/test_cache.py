from manufacturing_rag.cache import ResponseCache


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

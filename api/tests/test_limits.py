from test_api import client  # noqa: F401

from ustaad.limits import KEEP_CLIENTS, Limiter, client_of
from ustaad.main import MAX_PAID_CALLS_PER_MINUTE, get_language


def test_a_limit_ends_after_its_time(monkeypatch):
    now = 1000.0
    monkeypatch.setattr("ustaad.limits.time.monotonic", lambda: now)
    limiter = Limiter()
    assert [limiter.allow("x", "a", 2, 60) for _ in range(3)] == [True, True, False]
    assert limiter.allow("x", "b", 2, 60) and limiter.allow("y", "a", 2, 60)
    now += 61
    assert limiter.allow("x", "a", 2, 60)


def test_memory_has_an_end():
    limiter = Limiter()
    for i in range(KEEP_CLIENTS + 10):
        limiter.allow("x", str(i), 1, 60)
    assert len(limiter._seen) == KEEP_CLIENTS


def test_only_the_last_proxies_are_believed():
    assert client_of("fake, real", "proxy", 1) == "real"
    assert client_of("fake, real, web", "proxy", 2) == "real"
    assert client_of("fake", "peer", 0) == "peer"
    assert client_of("", "peer", 1) == "peer"


def test_over_the_limit_words_are_still_understood(client):  # noqa: F811
    from ustaad.main import app

    language = app.dependency_overrides[get_language]()

    class Paid:
        calls = 0

        def ask(self, system, text, schema):
            Paid.calls += 1
            return schema(symptom_ids=["low_power"])

    language.models = {"claude": Paid()}
    ask = {"text": "no pickup", "variant_id": "kiger-10t"}
    heard = [client.post("/understand", json=ask).json() for _ in range(32)]
    assert Paid.calls == MAX_PAID_CALLS_PER_MINUTE
    assert [h["source"] for h in heard[-2:]] == ["offline", "offline"]
    assert all("low_power" in h["symptoms"] for h in heard)

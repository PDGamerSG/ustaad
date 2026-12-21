import time

import pytest

from ustaad.auth import (
    BRAND,
    DEMO_CODE,
    MAX_FAILURES,
    MAX_FAILURES_OF_ALL,
    TOKEN_SECONDS,
    Auth,
    TooManyAttempts,
)
from ustaad.config import Settings


def make(**values) -> Auth:
    return Auth(Settings(_env_file=None, **values))


def test_demo_code_works_only_without_real_codes():
    assert make().sign_in("ws-tn-1", DEMO_CODE)
    real = make(workshop_codes={"ws-tn-1": "90210"}, secret_key="k")
    assert not real.is_demo
    assert real.sign_in("ws-tn-1", DEMO_CODE) is None
    assert real.sign_in("ws-mh-1", "") is None  # no code was set for this workshop
    assert real.account(real.sign_in("ws-tn-1", "90210")) == "ws-tn-1"


def test_tokens_cannot_be_changed_or_shared_between_servers():
    auth = make(secret_key="a")
    token = auth.sign_in("ws-tn-1", DEMO_CODE)
    payload, signature = token.split(".")
    other = make(secret_key="a").sign_in("ws-mh-1", DEMO_CODE).split(".")[0]
    assert auth.account(f"{other}.{signature}") is None
    assert make(secret_key="b").account(token) is None
    for junk in ("", ".", "x.y", "நல்ல.ok", payload):
        assert auth.account(junk) is None


def test_tokens_end(monkeypatch):
    auth = make()
    token = auth.sign_in("ws-tn-1", DEMO_CODE)
    later = time.time() + TOKEN_SECONDS + 1
    monkeypatch.setattr("ustaad.auth.time.time", lambda: later)
    assert auth.account(token) is None


def test_guessing_is_slowed_down():
    auth = make()
    for _ in range(MAX_FAILURES):
        assert auth.sign_in("ws-tn-1", "0000", "a") is None
    with pytest.raises(TooManyAttempts):
        auth.sign_in("ws-tn-1", DEMO_CODE, "a")
    assert auth.sign_in("ws-tn-1", DEMO_CODE, "b")  # the others can still work
    for i in range(MAX_FAILURES_OF_ALL - MAX_FAILURES):
        assert auth.sign_in("ws-tn-1", "0000", f"address {i}") is None
    with pytest.raises(TooManyAttempts):
        auth.sign_in("ws-tn-1", DEMO_CODE, "c")
    assert auth.sign_in("ws-mh-1", DEMO_CODE)


def test_the_manufacturer_has_its_own_code():
    real = make(workshop_codes={"ws-tn-1": "90210"}, brand_code="paris", secret_key="k")
    assert real.account(real.sign_in(BRAND, "paris")) == BRAND
    assert real.sign_in(BRAND, "90210") is None
    closed = make(workshop_codes={"ws-tn-1": "90210"}, secret_key="k")
    assert closed.sign_in(BRAND, DEMO_CODE) is None

import time

import pytest

from ustaad.auth import DEMO_CODE, MAX_FAILURES, TOKEN_SECONDS, Auth, TooManyAttempts
from ustaad.config import Settings


def make(**values) -> Auth:
    return Auth(Settings(_env_file=None, **values))


def test_demo_code_works_only_without_real_codes():
    assert make().sign_in("ws-tn-1", DEMO_CODE)
    real = make(workshop_codes={"ws-tn-1": "90210"}, secret_key="k")
    assert not real.is_demo
    assert real.sign_in("ws-tn-1", DEMO_CODE) is None
    assert real.sign_in("ws-mh-1", "") is None  # no code was set for this workshop
    assert real.workshop(real.sign_in("ws-tn-1", "90210")) == "ws-tn-1"


def test_tokens_cannot_be_changed_or_shared_between_servers():
    auth = make(secret_key="a")
    token = auth.sign_in("ws-tn-1", DEMO_CODE)
    payload, signature = token.split(".")
    other = make(secret_key="a").sign_in("ws-mh-1", DEMO_CODE).split(".")[0]
    assert auth.workshop(f"{other}.{signature}") is None
    assert make(secret_key="b").workshop(token) is None
    for junk in ("", ".", "x.y", "நல்ல.ok", payload):
        assert auth.workshop(junk) is None


def test_tokens_end(monkeypatch):
    auth = make()
    token = auth.sign_in("ws-tn-1", DEMO_CODE)
    later = time.time() + TOKEN_SECONDS + 1
    monkeypatch.setattr("ustaad.auth.time.time", lambda: later)
    assert auth.workshop(token) is None


def test_guessing_is_slowed_down():
    auth = make()
    for _ in range(MAX_FAILURES):
        assert auth.sign_in("ws-tn-1", "0000") is None
    with pytest.raises(TooManyAttempts):
        auth.sign_in("ws-tn-1", DEMO_CODE)
    assert auth.sign_in("ws-mh-1", DEMO_CODE)

"""Sign-in for workshops and for the manufacturer.

Only a signed-in workshop may close jobs, because closed jobs teach the graph and go
into the owner's service passport. Only the manufacturer may send notices.

Tokens are signed, not stored, so every API instance can check them.
"""

import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from collections import defaultdict, deque
from threading import Lock

from ustaad.config import Settings

log = logging.getLogger(__name__)

TOKEN_SECONDS = 12 * 60 * 60
MAX_FAILURES = 5
FAILURE_WINDOW_SECONDS = 60
DEMO_CODE = "1234"
BRAND = "brand"
"""The account of the manufacturer. No workshop may use this id."""


class TooManyAttempts(Exception):
    pass


class Auth:
    def __init__(self, settings: Settings) -> None:
        self._codes = {**settings.workshop_codes}
        if settings.brand_code:
            self._codes[BRAND] = settings.brand_code
        if self._codes and not settings.secret_key:
            log.warning("SECRET_KEY is not set. Workshops must sign in again after a restart.")
        self._key = (settings.secret_key or secrets.token_hex(32)).encode()
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    @property
    def is_demo(self) -> bool:
        """Without any code set, every account accepts the demo code."""
        return not self._codes

    def sign_in(self, account: str, code: str) -> str | None:
        """Return a token, or None if the code is wrong."""
        now = time.monotonic()
        with self._lock:
            failures = self._failures[account]
            while failures and now - failures[0] > FAILURE_WINDOW_SECONDS:
                failures.popleft()
            if len(failures) >= MAX_FAILURES:
                raise TooManyAttempts
            expected = DEMO_CODE if self.is_demo else self._codes.get(account, "")
            if not expected or not hmac.compare_digest(expected.encode(), code.encode()):
                failures.append(now)
                return None
            failures.clear()
        body = json.dumps({"account": account, "until": int(time.time()) + TOKEN_SECONDS})
        payload = base64.urlsafe_b64encode(body.encode()).decode()
        return f"{payload}.{self._sign(payload)}"

    def account(self, token: str) -> str | None:
        """The workshop id or BRAND that a valid token belongs to."""
        payload, _, signature = token.partition(".")
        if not hmac.compare_digest(self._sign(payload).encode(), signature.encode()):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload))
        return data["account"] if data["until"] > time.time() else None

    def _sign(self, payload: str) -> str:
        return hmac.new(self._key, payload.encode(), hashlib.sha256).hexdigest()

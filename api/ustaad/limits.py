"""Limits per client, so that one person cannot fill a workshop, block a sign-in or run
up the bill of the paid services.

Counts live in memory: each API instance counts for itself, and nothing about a client
is stored.
"""

import time
from collections import deque
from threading import Lock

HOUR = 60 * 60
KEEP_CLIENTS = 10_000


class Limiter:
    def __init__(self) -> None:
        self._seen: dict[tuple[str, str], deque[float]] = {}
        self._lock = Lock()

    def allow(self, what: str, client: str, times: int, seconds: float) -> bool:
        """Count one use, unless `client` has already had `times` uses in the last `seconds`."""
        now = time.monotonic()
        with self._lock:
            uses = self._seen.pop((what, client), None) or deque()
            while uses and now - uses[0] > seconds:
                uses.popleft()
            free = len(uses) < times
            if free:
                uses.append(now)
            self._seen[what, client] = uses  # the newest is last
            while len(self._seen) > KEEP_CLIENTS:
                del self._seen[next(iter(self._seen))]
        return free


def client_of(forwarded: str, peer: str, hops: int) -> str:
    """The address of the browser. Each proxy adds the address that it saw at the end of
    X-Forwarded-For, so only the last `hops` entries can be believed."""
    seen = [part.strip() for part in forwarded.split(",") if part.strip()]
    if not hops or not seen:
        return peer
    return seen[-min(hops, len(seen))]

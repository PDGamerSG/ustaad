"""Keeps the last two minutes of samples in memory, and keeps the link to the car alive."""

import json
import logging
import time
from collections import deque
from pathlib import Path
from threading import Event, Lock

from ustaad_bridge.sources import Source, SourceError

log = logging.getLogger(__name__)

KEEP_SECONDS = 120
RETRY_SECONDS = 3


class Window:
    def __init__(self, source: Source, interval: float, record: Path | None = None) -> None:
        self._source, self._interval, self._record = source, interval, record
        self._samples: deque[dict] = deque()
        self._dtcs: list[str] = []
        self._connected = False
        self._lock = Lock()

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "source": self._source.name,
                "connected": self._connected,
                "samples": list(self._samples),
                "dtcs": self._dtcs,
            }

    def _add(self, values: dict, dtcs: list[str]) -> None:
        now = time.monotonic()
        with self._lock:
            self._connected = True
            self._dtcs = list(dtcs)
            self._samples.append({"t": round(now, 2), "values": values})
            while now - self._samples[0]["t"] > KEEP_SECONDS:
                self._samples.popleft()
        if self._record:
            with self._record.open("a", encoding="utf-8") as file:
                file.write(json.dumps({"values": values, "dtcs": dtcs}) + "\n")

    def run(self, stop: Event) -> None:
        while not stop.is_set():
            try:
                self._source.open()
                log.info("connected to %s", self._source.name)
                while not stop.is_set():
                    self._add(*self._source.read())
                    stop.wait(self._interval)
            except SourceError as error:
                log.warning("%s. Trying again in %s s", error, RETRY_SECONDS)
                with self._lock:
                    self._connected = False
                stop.wait(RETRY_SECONDS)
            finally:
                self._source.close()

"""Places to read a car from. Each source gives values by signal path, and fault codes."""

import json
import time
from collections.abc import Iterator
from itertools import cycle
from pathlib import Path
from typing import Protocol

from ustaad_bridge import paths

Values = dict[str, bool | float | str]


class SourceError(Exception):
    """The link to the car is down. The caller reconnects."""


class Source(Protocol):
    name: str

    def open(self) -> None: ...

    def read(self) -> tuple[Values, list[str]]: ...

    def close(self) -> None: ...


class ObdSource:
    """OBD-II through an ELM327 adapter: USB, Bluetooth serial, or WiFi (socket://ip:port)."""

    name = "obd"
    DTC_EVERY_SECONDS = 20

    def __init__(self, port: str, baudrate: int = 38400) -> None:
        self._port, self._baudrate = port, baudrate
        self._link = None
        self._dtcs: list[str] = []
        self._dtcs_at = float("-inf")

    def open(self) -> None:
        import obd

        self._link = obd.OBD(self._port, baudrate=self._baudrate, fast=False, timeout=1)
        if not self._link.is_connected():
            self.close()
            raise SourceError("the adapter does not see a running car")
        c = obd.commands
        wanted = {
            paths.SPEED: c.SPEED,
            paths.RPM: c.RPM,
            paths.COOLANT: c.COOLANT_TEMP,
            paths.THROTTLE: c.THROTTLE_POS,
            paths.INTAKE_PRESSURE: c.INTAKE_PRESSURE,
            paths.VOLTAGE: c.CONTROL_MODULE_VOLTAGE,
        }
        self._commands = {p: cmd for p, cmd in wanted.items() if self._link.supports(cmd)}
        # Older cars do not report module voltage. The adapter measures it at the plug.
        self._commands.setdefault(paths.VOLTAGE, c.ELM_VOLTAGE)
        self._get_dtc = c.GET_DTC
        self._dtcs_at = float("-inf")

    def read(self) -> tuple[Values, list[str]]:
        values: Values = {}
        for path, command in self._commands.items():
            answer = self._link.query(command)
            if not answer.is_null():
                values[path] = round(float(answer.value.magnitude), 2)
        if not values:
            raise SourceError("the car stopped answering")
        if time.monotonic() - self._dtcs_at > self.DTC_EVERY_SECONDS:
            answer = self._link.query(self._get_dtc)
            if not answer.is_null():
                self._dtcs = [code for code, _ in answer.value]
                self._dtcs_at = time.monotonic()
        return values, self._dtcs

    def close(self) -> None:
        if self._link is not None:
            self._link.close()
            self._link = None


class KuksaSource:
    """Eclipse KUKSA data broker, the open in-vehicle store for VSS signals."""

    name = "kuksa"

    def __init__(
        self, host: str, port: int, token: str | None = None, root_ca: Path | None = None
    ) -> None:
        self._host, self._port, self._token, self._root_ca = host, port, token, root_ca
        self._client = None

    def open(self) -> None:
        from kuksa_client.grpc import VSSClient, VSSClientError

        self._error = VSSClientError
        client = VSSClient(
            self._host, self._port, token=self._token, root_certificates=self._root_ca
        )
        try:
            client.connect()
        except (VSSClientError, OSError) as error:
            raise SourceError(f"no data broker at {self._host}:{self._port}") from error
        self._client = client
        self._known = [p for p in [*paths.ALL, paths.DTC_LIST] if self._exists(p)]
        if not self._known:
            self.close()
            raise SourceError("the data broker has none of the signals")

    def _exists(self, path: str) -> bool:
        """A car offers only part of the catalogue, and one unknown path fails a whole read."""
        try:
            self._client.get_current_values([path])
            return True
        except self._error as error:
            if "not_found" in str(error) or "NOT_FOUND" in str(error):
                return False
            raise SourceError("the data broker refused a read") from error

    def read(self) -> tuple[Values, list[str]]:
        try:
            points = self._client.get_current_values(self._known)
        except self._error as error:
            raise SourceError("the data broker stopped answering") from error
        values = {p: d.value for p, d in points.items() if d is not None and d.value is not None}
        codes = values.pop(paths.DTC_LIST, None)
        return values, list(codes.values) if codes is not None else []

    def close(self) -> None:
        if self._client is not None:
            self._client.disconnect()
            self._client = None


class ReplaySource:
    """Plays a recording (one JSON object per line) in a loop."""

    name = "replay"

    def __init__(self, file: Path) -> None:
        self._file = file
        self._rows: Iterator[dict] = iter(())

    def open(self) -> None:
        lines = self._file.read_text(encoding="utf-8").splitlines()
        rows = [json.loads(line) for line in lines if line.strip()]
        if not rows:
            raise SourceError(f"{self._file} is empty")
        self._rows = cycle(rows)

    def read(self) -> tuple[Values, list[str]]:
        row = next(self._rows)
        return row["values"], row.get("dtcs", [])

    def close(self) -> None:
        pass

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from threading import Event, Thread

import pytest
import yaml

from ustaad_bridge import paths
from ustaad_bridge.server import make_server
from ustaad_bridge.sources import KuksaSource, ObdSource, ReplaySource, SourceError
from ustaad_bridge.window import Window

RULES = Path(__file__).parents[2] / "api/ustaad/knowledge/signals.yaml"
ELM_PORT = 35017


def test_bridge_and_api_use_the_same_signals():
    book = yaml.safe_load(RULES.read_text(encoding="utf-8"))
    assert set(paths.ALL) == {p for ps in book["signals"].values() for p in ps}


@pytest.fixture
def elm(tmp_path):
    """A car that does not exist: the emulator speaks the ELM327 protocol over TCP."""
    process = subprocess.Popen(
        [sys.executable, "-m", "elm", "-s", "car", "-n", str(ELM_PORT), "-b", tmp_path / "elm.txt"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=tmp_path,
    )
    time.sleep(3)
    yield f"socket://127.0.0.1:{ELM_PORT}"
    process.terminate()
    process.wait(timeout=5)


def test_obd_adapter(elm):
    source = ObdSource(elm)
    source.open()
    values, dtcs = source.read()
    source.close()
    assert values[paths.RPM] > 0
    assert -40 <= values[paths.COOLANT] <= 215
    assert 10 < values[paths.VOLTAGE] < 16
    assert values.keys() <= set(paths.ALL)
    assert isinstance(dtcs, list)


def test_obd_without_a_car():
    with pytest.raises(SourceError):
        ObdSource("socket://127.0.0.1:1").open()


@pytest.mark.skipif(not os.getenv("TEST_KUKSA_PORT"), reason="TEST_KUKSA_PORT is not set")
def test_kuksa_broker():
    from kuksa_client.grpc import Datapoint, VSSClient

    port = int(os.environ["TEST_KUKSA_PORT"])
    with VSSClient("127.0.0.1", port) as car:
        car.set_current_values(
            {
                paths.COOLANT: Datapoint(118.0),
                f"{paths.WHEELS[0]}.Tire.IsPressureLow": Datapoint(True),
                paths.DTC_LIST: Datapoint("[P0217, P0480]"),
            }
        )
    source = KuksaSource("127.0.0.1", port)
    source.open()
    values, dtcs = source.read()
    source.close()
    assert values[paths.COOLANT] == 118
    assert values[f"{paths.WHEELS[0]}.Tire.IsPressureLow"] is True
    assert dtcs == ["P0217", "P0480"]
    json.dumps(values)


class Flaky:
    """Fails on the second read, like a pulled adapter."""

    name = "flaky"

    def __init__(self):
        self.opened = self.reads = 0

    def open(self):
        self.opened += 1

    def read(self):
        self.reads += 1
        if self.reads == 2:
            raise SourceError("gone")
        return {paths.SPEED: 1.0}, []

    def close(self):
        pass


def run(window, until):
    stop = Event()
    thread = Thread(target=window.run, args=(stop,))
    thread.start()
    deadline = time.monotonic() + 5
    while not until() and time.monotonic() < deadline:
        time.sleep(0.02)
    stop.set()
    thread.join(timeout=5)
    assert until()


def test_window_reconnects(monkeypatch):
    monkeypatch.setattr("ustaad_bridge.window.RETRY_SECONDS", 0.05)
    source = Flaky()
    window = Window(source, interval=0.01)
    run(window, lambda: source.opened >= 2 and len(window.snapshot()["samples"]) >= 2)
    assert window.snapshot()["connected"]


def test_record_then_replay(tmp_path):
    file = tmp_path / "drive.jsonl"
    first = tmp_path / "in.jsonl"
    first.write_text('{"values": {"Vehicle.Speed": 12}, "dtcs": ["P0299"]}\n')
    window = Window(ReplaySource(first), interval=0.01, record=file)
    run(window, lambda: len(window.snapshot()["samples"]) >= 3)
    again = ReplaySource(file)
    again.open()
    assert again.read() == ({"Vehicle.Speed": 12}, ["P0299"])


def test_only_the_screen_may_read_the_car():
    window = Window(Flaky(), interval=1)
    server = make_server(window, 0, ["http://localhost:3000"])
    Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/window"

    def get(origin):
        return urllib.request.urlopen(urllib.request.Request(url, headers={"Origin": origin}))

    reply = get("http://localhost:3000")
    assert reply.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"
    assert json.load(reply)["connected"] is False
    with pytest.raises(urllib.error.HTTPError) as refused:
        get("https://evil.example")
    assert refused.value.code == 403
    server.shutdown()

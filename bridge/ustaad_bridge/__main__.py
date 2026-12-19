"""Run the bridge: ustaad-bridge obd --port /dev/ttyUSB0"""

import argparse
import logging
from pathlib import Path
from threading import Event, Thread

from ustaad_bridge.server import make_server
from ustaad_bridge.sources import KuksaSource, ObdSource, ReplaySource, Source
from ustaad_bridge.window import Window


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="ustaad-bridge", description=__doc__)
    parser.add_argument("--serve-port", type=int, default=8765)
    parser.add_argument("--interval", type=float, default=1.0, help="seconds between samples")
    parser.add_argument("--record", type=Path, help="also write the samples to this file")
    parser.add_argument(
        "--origin",
        action="append",
        help="web address that may read the car (default http://localhost:3000)",
    )
    sub = parser.add_subparsers(dest="source", required=True)
    obd = sub.add_parser("obd", help="ELM327 adapter in the OBD-II port")
    obd.add_argument("--port", required=True, help="/dev/ttyUSB0, or socket://192.168.0.10:35000")
    obd.add_argument("--baudrate", type=int, default=38400)
    kuksa = sub.add_parser("kuksa", help="Eclipse KUKSA data broker")
    kuksa.add_argument("--host", default="127.0.0.1")
    kuksa.add_argument("--port", type=int, default=55555)
    kuksa.add_argument("--token-file", type=Path)
    kuksa.add_argument("--root-ca", type=Path)
    replay = sub.add_parser("replay", help="play a recording")
    replay.add_argument("file", type=Path)
    return parser.parse_args(argv)


def make_source(args: argparse.Namespace) -> Source:
    if args.source == "obd":
        return ObdSource(args.port, args.baudrate)
    if args.source == "kuksa":
        token = args.token_file.read_text(encoding="utf-8").strip() if args.token_file else None
        return KuksaSource(args.host, args.port, token, args.root_ca)
    return ReplaySource(args.file)


def main() -> None:
    args = parse()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    window, stop = Window(make_source(args), args.interval, args.record), Event()
    reader = Thread(target=window.run, args=(stop,), daemon=True)
    reader.start()
    server = make_server(window, args.serve_port, args.origin or ["http://localhost:3000"])
    logging.info("car data at http://127.0.0.1:%s/window", args.serve_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
        reader.join(timeout=5)


if __name__ == "__main__":
    main()

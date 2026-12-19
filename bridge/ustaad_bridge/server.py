"""Serves the window to the in-car screen on this machine only."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ustaad_bridge.window import Window


def make_server(window: Window, port: int, origins: list[str]) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            origin = self.headers.get("Origin")
            if origin is not None and origin not in origins:
                self._send(403, {"detail": "this page may not read the car"})
            elif self.path != "/window":
                self._send(404, {"detail": "not found"})
            else:
                self._send(200, window.snapshot(), origin)

        def _send(self, status: int, body: dict, origin: str | None = None) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Vary", "Origin")
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args) -> None:
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)

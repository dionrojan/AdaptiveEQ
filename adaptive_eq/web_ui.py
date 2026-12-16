"""Lightweight local HTTP server for the AdaptiveEQ web UI and REST API."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from adaptive_eq.controller import AdaptiveEQController

_INDEX_PATH = Path(__file__).parent / "static" / "index.html"


def create_server(
    controller: AdaptiveEQController,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer wired to the given AdaptiveEQController."""

    class Handler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: Any) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8")
            return json.loads(raw) if raw else {}

        def do_GET(self) -> None:
            if self.path in ("/", "/index.html"):
                html = _INDEX_PATH.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
                return
            if self.path == "/api/state":
                self._send_json(200, controller.get_state())
                return
            if self.path == "/api/stats":
                self._send_json(200, controller.get_stats())
                return
            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            try:
                data = self._read_json()
                if self.path == "/api/auto":
                    self._send_json(200, controller.set_auto_eq(bool(data.get("enabled", True))))
                    return
                if self.path == "/api/preset":
                    self._send_json(200, controller.select_profile(str(data["profile"])))
                    return
                if self.path == "/api/gains":
                    self._send_json(200, controller.set_custom_gains(list(data["gains"])))
                    return
                if self.path == "/api/override/save":
                    self._send_json(200, controller.save_override())
                    return
                if self.path == "/api/override/clear":
                    self._send_json(200, controller.clear_override())
                    return
                self._send_json(404, {"error": "Not found"})
            except (KeyError, ValueError, TypeError, json.JSONDecodeError) as exc:
                self._send_json(400, {"error": str(exc)})

        def log_message(self, format: str, *args: Any) -> None:
            # Keep terminal output focused on track/EQ events instead of HTTP polling logs.
            return

    return ThreadingHTTPServer((host, port), Handler)

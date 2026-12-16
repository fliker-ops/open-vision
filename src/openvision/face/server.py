"""Tiny localhost server that serves the face page and its live state."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

FACE_HTML = Path(__file__).with_name("face.html")
STATES = {"idle", "listening", "thinking", "working", "speaking", "alert", "sleeping"}


class FaceServer:
    def __init__(self, port: int = 0) -> None:
        self._state: dict[str, Any] = {"state": "idle", "level": 0.0}
        self._lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                path = self.path.split("?", 1)[0]
                if path == "/state":
                    with owner._lock:
                        body = json.dumps(owner._state).encode()
                    ctype = "application/json"
                elif path in {"/", "/face", "/index.html"}:
                    body, ctype = FACE_HTML.read_bytes(), "text/html; charset=utf-8"
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: Any) -> None:  # keep the terminal clean
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        host, port = self.httpd.server_address[:2]
        return f"http://{host}:{port}/"

    def start(self) -> FaceServer:
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True,
                                        name="vision-face")
        self._thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    def set_state(self, state: str, level: float = 0.0) -> None:
        if state not in STATES:
            raise ValueError(f"Unknown face state: {state}")
        with self._lock:
            self._state = {"state": state, "level": max(0.0, min(1.0, level))}

    @property
    def state(self) -> str:
        with self._lock:
            return str(self._state["state"])

    def on_event(self, event: str, data: dict[str, Any]) -> None:
        """Map assistant events to expressions (plug into Assistant listeners)."""
        mapping = {"thinking": "thinking", "tool_start": "working", "reply": "speaking",
                   "listening": "listening", "idle": "idle", "reminder": "alert",
                   "permission": "alert"}
        if event in mapping:
            self.set_state(mapping[event])

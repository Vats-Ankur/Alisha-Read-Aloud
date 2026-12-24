"""Local bridge: lets the browser extension, the Office add-ins and the File Explorer menu
send text to the running Read Aloud app.

It listens on 127.0.0.1 only. Requests made from a web page carry that page's Origin,
and are refused unless the origin is a browser extension or the configured Office
add-in host. That way, a website you visit cannot make Read Aloud speak. The Host header
is checked too, which blocks DNS-rebinding tricks.

API (JSON):
    GET  /status                     -> {"app": "read_aloud", "version": ..., "state": ...}
    POST /speak    {"text": "..."}   -> starts reading the text
    POST /control  {"action": "pause" | "stop" | "skip"}
"""

from __future__ import annotations

import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from . import __version__

log = logging.getLogger("read_aloud")
DEFAULT_PORT = 47821
MAX_BODY = 4 * 1024 * 1024
EXTENSION_SCHEMES = ("chrome-extension://", "moz-extension://", "extension://")


class Handlers:
    def __init__(self, speak: Callable[[str, str], None], control: Callable[[str], None],
                 state: Callable[[], str]):
        self.speak, self.control, self.state = speak, control, state


def origin_allowed(origin: str | None, office_origins: tuple[str, ...]) -> bool:
    """No Origin: a local program (Office desktop add-in, Explorer menu). Otherwise only extensions and the add-in host."""
    if origin is None:
        return True
    return origin.startswith(EXTENSION_SCHEMES) or origin in office_origins


def host_allowed(host: str | None, port: int) -> bool:
    return host in (f"127.0.0.1:{port}", f"localhost:{port}")


def make_handler(handlers: Handlers, port: int, office_origins: tuple[str, ...]):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ReadAloud"

        def log_message(self, fmt, *args):  # keep request text out of logs
            pass

        def _cors(self, origin: str | None) -> None:
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")

        def _reply(self, code: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(code)
            self._cors(self.headers.get("Origin"))
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _discard_body(self) -> None:
            """Read and drop a refused request's body. Closing with unread data makes Windows reset
            the connection, and the caller would see a network error instead of the refusal."""
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return
            if 0 < length <= MAX_BODY:
                self.rfile.read(length)

        def _check(self) -> bool:
            origin = self.headers.get("Origin")
            if not host_allowed(self.headers.get("Host"), port):
                self._discard_body()
                self.send_error(403, "Bad host")
                return False
            if not origin_allowed(origin, office_origins):
                log.warning("bridge: refused request from origin %s", origin)
                self._discard_body()
                self.send_error(403, "Origin not allowed")
                return False
            return True

        def do_OPTIONS(self):
            if not self._check():
                return
            self.send_response(204)
            self._cors(self.headers.get("Origin"))
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Access-Control-Max-Age", "600")
            self.end_headers()

        def do_GET(self):
            if not self._check():
                return
            if self.path == "/status":
                self._reply(200, {"app": "read_aloud", "version": __version__, "state": handlers.state()})
            else:
                self._reply(404, {"error": "not found"})

        def do_POST(self):
            if not self._check():
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_BODY:
                self._reply(413 if length > MAX_BODY else 400, {"error": "bad body size"})
                return
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._reply(400, {"error": "invalid JSON"})
                return
            if self.path == "/speak":
                text = body.get("text")
                if not isinstance(text, str) or not text.strip():
                    self._reply(400, {"error": "text is empty"})
                    return
                if handlers.state() == "loading":
                    self._reply(503, {"error": "voice is still loading"})
                    return
                source = str(body.get("source", "unknown"))[:40]
                log.info("bridge: speak request from %s, %d characters", source, len(text))
                handlers.speak(text, source)
                self._reply(200, {"ok": True})
            elif self.path == "/control":
                action = body.get("action")
                if action not in ("pause", "stop", "skip"):
                    self._reply(400, {"error": "unknown action"})
                    return
                handlers.control(action)
                self._reply(200, {"ok": True})
            else:
                self._reply(404, {"error": "not found"})

    return Handler


class BridgeServer:
    def __init__(self, handlers: Handlers, port: int = DEFAULT_PORT, office_origins: tuple[str, ...] = ()):
        self.port = port
        self._server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(handlers, port, office_origins))
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True, name="read-aloud-bridge")

    def start(self) -> None:
        self._thread.start()
        log.info("bridge: listening on 127.0.0.1:%d", self.port)

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()

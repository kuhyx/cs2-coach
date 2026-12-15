"""Web GUI server: drills, progress and planning on http://127.0.0.1:8765

Usage: python -m coach.gui [--port 8765]

Serves the Astro build in web/dist and a small JSON API. Per request it checks
Host (blocks DNS rebinding); writes also need a same-origin Origin header and
this launch's token, which every HTML page carries in <meta name="cs2c-token">.
"""
from __future__ import annotations

import argparse
import json
import secrets
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from coach import gui_data, matchfetch, practice
from coach.paths import ROOT

DIST = ROOT / "web" / "dist"
TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
         ".json": "application/json", ".woff2": "font/woff2", ".png": "image/png", ".ico": "image/x-icon"}
TOKEN_HEADER = "X-CS2C-Token"
MAX_BODY = 64 * 1024


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int) -> None:
        super().__init__(("127.0.0.1", port), Handler)
        self.token = secrets.token_urlsafe(24)
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}


class Handler(BaseHTTPRequestHandler):
    server: Server

    def log_message(self, *_a) -> None:
        pass

    def _send(self, code: int, body: bytes, ctype: str = "application/json", cache: str = "no-store") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith(("text", "application/json")) else ""))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj: object) -> None:
        self._send(code, json.dumps(obj, default=str).encode())

    def _host_ok(self) -> bool:
        if self.headers.get("Host") in self.server.hosts:
            return True
        self._json(421, {"error": "host"})
        return False

    def do_GET(self) -> None:
        if not self._host_ok():
            return
        path = urlsplit(self.path).path
        if path == "/api/state":
            return self._json(200, gui_data.state())
        if path == "/api/health":
            return self._json(200, gui_data.health())
        if path == "/api/live":
            return self._json(200, practice.live())
        if path.startswith("/api/"):
            return self._json(404, {"error": "not found"})
        self._static(path)

    def _static(self, path: str) -> None:
        if not DIST.is_dir():
            return self._send(503, b"web/dist missing: run `pnpm -C web build`", "text/plain")
        f = (DIST / path.lstrip("/")).resolve()
        if f.is_dir():
            f = f / "index.html"
        code = 200
        if not f.is_relative_to(DIST.resolve()) or not f.is_file():
            code, f = 404, DIST / "404.html"
            if not f.is_file():
                return self._send(404, b"not found", "text/plain")
        body = f.read_bytes()
        if f.suffix == ".html":
            meta = f'<meta name="cs2c-token" content="{self.server.token}">'.encode()
            return self._send(code, body.replace(b"<head>", b"<head>" + meta, 1), "text/html")
        hashed = "/assets/" in f.as_posix()
        self._send(200, body, TYPES.get(f.suffix, "application/octet-stream"),
                   "public, max-age=31536000, immutable" if hashed else "no-cache")

    def _body(self) -> dict | None:
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            self._json(413, {"error": "too large"})
            return None
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except ValueError:
            self._json(400, {"error": "bad json"})
            return None
        return body

    def do_POST(self) -> None:
        if not self._host_ok():
            return
        if urlsplit(self.path).path == "/api/gsi":  # CS2 itself: no Origin, own auth token in the body
            body = self._body()
            if body is None:
                return
            if not practice.gsi_auth_ok(body):
                return self._json(403, {"error": "token"})
            practice.on_gsi(body)
            matchfetch.on_gsi(body)  # a match ended: its demo is due
            return self._json(200, {"ok": True})
        origin = self.headers.get("Origin")
        if origin is None or urlsplit(origin).netloc not in self.server.hosts:
            return self._json(403, {"error": "origin"})
        if not secrets.compare_digest(self.headers.get(TOKEN_HEADER, ""), self.server.token):
            return self._json(403, {"error": "token"})
        body = self._body()
        if body is None:
            return
        path = urlsplit(self.path).path
        if not path.startswith("/api/"):
            return self._json(404, {"error": "not found"})
        try:
            gui_data.apply(path.removeprefix("/api/"), body)
        except gui_data.BadRequest as e:
            return self._json(400, {"error": str(e)})
        except practice.PracticeError as e:
            return self._json(409, {"error": e.code, "detail": e.detail})
        except KeyError:
            return self._json(404, {"error": "not found"})
        self._json(200, {"ok": True})


def _upkeep() -> None:
    """Auto-log finished sessions, keep the GSI cfg in place (CS2 may install later), fetch match demos."""
    while True:
        time.sleep(15)
        try:
            practice.tick()
            practice.install_gsi()
            matchfetch.upkeep()  # a due demo fetch once CS2 is closed
        except Exception:  # noqa: BLE001 - the server must keep running
            traceback.print_exc()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    srv = Server(a.port)
    try:
        print("GSI cfg:", practice.install_gsi(), flush=True)
    except OSError:
        traceback.print_exc()
    threading.Thread(target=_upkeep, daemon=True).start()
    print(f"cs2-coach GUI on http://127.0.0.1:{a.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()


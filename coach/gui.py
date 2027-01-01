"""The coach's API for the app (app/): drills, progress, matches and reviews on http://127.0.0.1:8765

Usage: python -m coach.gui [--port 8765]

One UI (kuhy, 2026-12-17: "both cs2 desktop and mobile should use the same codebase"): the
Flutter app, its Linux build on the desktop (scripts/open_ui.sh) and the APK on the phone. No web
pages. Per request it checks Host (blocks DNS rebinding). The app reaches it on 127.0.0.1 and,
from the phone, on the WireGuard and LAN addresses (coach.gui_app.app_hosts, one listener each).
Every write needs the app token (X-CS2C-App, data/app_token); on a non-loopback listener every
read does too. CS2's GSI posts on loopback with its own token in the body.
"""
from __future__ import annotations

import argparse
import fcntl
import gzip
import json
import os
import signal
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from coach import cliplock, dmrequeue, dmstripstart, dmwatch, gui_app, gui_data, matchfetch, practice
from coach import rejoin

MAX_BODY = 64 * 1024
JSON = "application/json; charset=utf-8"
GZIP_OVER = 1024  # bytes: a smaller answer goes out as it is
STOP_WAIT_S = 170.0  # a drill start: its server boot (peekserver.READY_S 120 s) and CS2's launch
UPKEEP = threading.Lock()  # one upkeep round: a logged drill and the next one's start


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, addr: str = "127.0.0.1") -> None:
        super().__init__((addr, port), Handler)
        self.remote = addr != "127.0.0.1"  # the phone: the app token or nothing
        self.hosts = {f"{addr}:{port}"} if self.remote else {f"127.0.0.1:{port}", f"localhost:{port}"}


class Handler(BaseHTTPRequestHandler):
    server: Server

    def log_message(self, *_a) -> None:
        pass

    def _send(self, code: int, body: bytes, ctype: str = JSON, headers: dict | None = None) -> None:
        out = {"Content-Type": ctype, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"} | (headers or {})
        if ctype.startswith("application/json") and "Content-Encoding" not in out:
            out["Vary"] = "Accept-Encoding"
            # the app's state is 1.3 MB of text, too slow on mobile data as it is
            if len(body) > GZIP_OVER and "gzip" in (self.headers.get("Accept-Encoding") or ""):
                body = gzip.compress(body, 5)
                out["Content-Encoding"] = "gzip"
        self.send_response(code)
        for k, v in (out | {"Content-Length": str(len(body))}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj: object) -> None:
        self._send(code, json.dumps(obj, default=str).encode())

    def _host_ok(self) -> bool:
        if self.headers.get("Host") in self.server.hosts:
            return True
        self._json(421, {"error": "host"})
        return False

    def _app(self) -> bool:
        """The request carries the app token."""
        return gui_app.token_ok(self.headers.get(gui_app.HEADER))

    def _gate(self) -> bool:
        """Host ok, and on a phone-facing listener the app token too."""
        if not self._host_ok():
            return False
        if self.server.remote and not self._app():
            self._json(403, {"error": "app token"})
            return False
        return True

    def do_GET(self) -> None:
        if not self._gate():
            return
        path = urlsplit(self.path).path
        r = gui_app.route(path)
        if isinstance(r, tuple):
            return self._send(*r)
        if r is not None:
            return gui_app.send_file(self, r)
        if path == "/api/state":
            return self._json(200, gui_data.state())
        if path == "/api/health":
            return self._json(200, gui_data.health())
        if path == "/api/live":
            return self._json(200, practice.live())
        self._json(404, {"error": "not found"})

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
        if not self._gate():
            return
        if urlsplit(self.path).path == "/api/gsi" and not self.server.remote:  # CS2 itself: no Origin, own auth token in the body
            body = self._body()
            if body is None:
                return
            if not practice.gsi_auth_ok(body):
                return self._json(403, {"error": "token"})
            if cliplock.recording():  # the POV clip recorder's headless CS2 playing a demo, not him
                return self._json(200, {"ok": True, "ignored": "clip"})
            practice.on_gsi(body)
            matchfetch.on_gsi(body)  # a match ended: its demo is due
            return self._json(200, {"ok": True})
        if not self._app():
            return self._json(403, {"error": "app token"})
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


def listen(port: int, up: dict[str, Server]) -> None:
    """A listener for each app host not yet served (wg0 may come up after us)."""
    for addr in gui_app.app_hosts():
        if addr in up or addr == "127.0.0.1":
            continue
        try:
            srv = Server(port, addr)
        except OSError:
            continue  # not up yet: next round
        up[addr] = srv
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        print(f"cs2-coach app API on http://{addr}:{port}", flush=True)


def _upkeep(port: int = 0, up: dict | None = None) -> None:
    """Auto-log finished sessions, keep the GSI cfg in place (CS2 may install later), fetch match
    demos, listen on the phone's addresses once they exist."""
    while True:
        time.sleep(rejoin.upkeep_s(practice._load_active()))
        try:
            if up is not None:
                listen(port, up)
            with UPKEEP:
                practice.tick()
            practice.install_gsi()
            matchfetch.upkeep()  # a due demo fetch once CS2 is closed
        except Exception:  # noqa: BLE001 - the server must keep running
            traceback.print_exc()


def settle(wait: float = STOP_WAIT_S, poll: float = 0.2) -> bool:
    """Wait for the session work in flight and hold it: an upkeep round, a drill start (its
    server boot and launch), then the session lock (a log: tracker, ledger, history). Held,
    nothing of it is cut half done. False if one still ran after `wait` s."""
    end = time.monotonic() + wait
    if not UPKEEP.acquire(timeout=wait):
        return False
    lock = (practice.DATA / "starting.lock").open("a")  # practice.start's one_start ("a": keeps its drill id)
    while True:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if time.monotonic() >= end:
                return False
            time.sleep(poll)
    return practice.LOCK.acquire(timeout=max(0.0, end - time.monotonic()))


def stop() -> None:
    """systemd's stop (run.sh restarts the coach for new code, mid-drill too: kuhy, 2026-12-17:
    "make it so that the app is resilient to being rebuilt even in the middle of a drill"). It
    keeps serving (GSI posts count his minutes) until settle() holds the session work, then
    exits; the session lives on disk (practice.ACTIVE) and the new coach takes it from there."""
    print("stopping: " + ("session work settled" if settle() else "still busy, stopping anyway"), flush=True)
    sys.stdout.flush()
    os._exit(0)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    srv = Server(a.port)
    try:
        print("GSI cfg:", practice.install_gsi(), flush=True)
    except OSError:
        traceback.print_exc()
    up: dict[str, Server] = {}
    gui_app.app_token()
    listen(a.port, up)
    dmstripstart.resume(practice._load_active(), practice.MAX_SESSION)  # restarted mid-DM: his strip
    threading.Thread(target=dmwatch.run, args=(practice,), daemon=True).start()  # and one that dies later
    threading.Thread(target=dmrequeue.run, args=(practice,), daemon=True).start()  # a DM queue that died
    threading.Thread(target=_upkeep, args=(a.port, up), daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=stop, daemon=True).start())
    print(f"cs2-coach API on http://127.0.0.1:{a.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()


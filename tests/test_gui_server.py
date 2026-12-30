"""coach.gui: Host and app-token checks and the JSON API routes (no web pages: the app is the UI).

The server runs on an ephemeral 127.0.0.1 port in a thread (never the real 8765);
the app token, gui_data and practice are faked.
"""
from __future__ import annotations

import fcntl
import gzip
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from coach import gui
from coach.launch import PracticeError


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.srv = gui.Server(0)
        cls.port = cls.srv.server_address[1]
        cls.host = f"127.0.0.1:{cls.port}"
        cls.srv.hosts = {cls.host, f"localhost:{cls.port}"}
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.thread.join(5)

    def setUp(self) -> None:
        p = mock.patch.object(gui.gui_app, "token_ok", side_effect=lambda sent: sent == "apptok")
        p.start()
        self.addCleanup(p.stop)

    def patch(self, target: object, name: str, **kw: object) -> mock.MagicMock:
        p = mock.patch.object(target, name, **kw)
        m = p.start()
        self.addCleanup(p.stop)
        return m

    def req(self, method: str, path: str, body: bytes | None = None, host: str | None = None,
            **headers: str) -> tuple[int, dict, bytes]:
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            c.request(method, path, body=body, headers={"Host": host or self.host} | headers)
            r = c.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            c.close()

    def post(self, path: str, obj: object = None, raw: bytes | None = None, **headers: str) -> tuple[int, object]:
        h = {"X-CS2C-App": "apptok"} | headers
        h = {k: v for k, v in h.items() if v is not None}
        body = raw if raw is not None else (None if obj is None else json.dumps(obj).encode())
        code, _h, out = self.req("POST", path, body, **h)
        return code, json.loads(out)

    # --- GET -------------------------------------------------------------

    def test_server_init_hosts(self) -> None:
        with mock.patch.object(gui.ThreadingHTTPServer, "__init__", return_value=None) as init:
            s = gui.Server(4321)
        init.assert_called_once_with(("127.0.0.1", 4321), gui.Handler)
        self.assertEqual(s.hosts, {"127.0.0.1:4321", "localhost:4321"})

    def test_wrong_host_is_refused(self) -> None:
        state = self.patch(gui.gui_data, "state")
        code, _h, body = self.req("GET", "/api/state", host="evil.example:8765")
        self.assertEqual((code, json.loads(body)), (421, {"error": "host"}))
        code, _h, _b = self.req("POST", "/api/gsi", b"{}", host="evil.example")
        self.assertEqual(code, 421)
        state.assert_not_called()

    def test_api_routes(self) -> None:
        self.patch(gui.gui_data, "state", return_value={"today": "2026-12-15"})
        self.patch(gui.gui_data, "health", return_value={"now": 1.5})
        self.patch(gui.practice, "live", return_value=None)
        code, h, body = self.req("GET", "/api/state?x=1")
        self.assertEqual((code, json.loads(body)), (200, {"today": "2026-12-15"}))
        self.assertEqual(h["Content-Type"], "application/json; charset=utf-8")
        self.assertEqual(h["Cache-Control"], "no-store")
        self.assertEqual(h["X-Content-Type-Options"], "nosniff")
        self.assertEqual(json.loads(self.req("GET", "/api/health")[2]), {"now": 1.5})
        self.assertIsNone(json.loads(self.req("GET", "/api/live")[2]))
        code, _h, body = self.req("GET", "/api/nope")
        self.assertEqual((code, json.loads(body)), (404, {"error": "not found"}))

    def test_a_big_answer_is_packed_for_who_unpacks_it(self) -> None:
        big = {"reviews": ["the same words again"] * 500}
        self.patch(gui.gui_data, "state", return_value=big)
        code, h, plain = self.req("GET", "/api/state")
        self.assertEqual((code, json.loads(plain), h.get("Content-Encoding")), (200, big, None))
        code, h, body = self.req("GET", "/api/state", **{"Accept-Encoding": "gzip"})
        self.assertEqual((code, h["Content-Encoding"], h["Content-Length"]), (200, "gzip", str(len(body))))
        self.assertEqual(gzip.decompress(body), plain)
        self.assertLess(len(body), len(plain) / 10)
        # a small one goes out as it is
        _code, h, body = self.req("GET", "/api/nope", **{"Accept-Encoding": "gzip"})
        self.assertEqual((h.get("Content-Encoding"), json.loads(body)), (None, {"error": "not found"}))

    def test_no_web_pages(self) -> None:
        for path in ("/", "/drills/", "/index.html"):
            code, h, body = self.req("GET", path)
            self.assertEqual((code, json.loads(body)), (404, {"error": "not found"}))
            self.assertEqual(h["Content-Type"], "application/json; charset=utf-8")

    # --- POST ------------------------------------------------------------

    def test_gsi_post(self) -> None:
        auth = self.patch(gui.practice, "gsi_auth_ok", return_value=False)
        on_gsi = self.patch(gui.practice, "on_gsi")
        # CS2 sends no app token: the body carries its own.
        code, _h, body = self.req("POST", "/api/gsi", b'{"auth": {"token": "bad"}}')
        self.assertEqual((code, json.loads(body)), (403, {"error": "token"}))
        on_gsi.assert_not_called()
        auth.return_value = True
        code, _h, body = self.req("POST", "/api/gsi", b'{"map": {"name": "aim_botz"}}')
        self.assertEqual((code, json.loads(body)), (200, {"ok": True}))
        on_gsi.assert_called_once_with({"map": {"name": "aim_botz"}})
        code, _h, body = self.req("POST", "/api/gsi", b"not json")
        self.assertEqual((code, json.loads(body)), (400, {"error": "bad json"}))

    def test_gsi_ignored_while_the_clip_recorder_runs(self) -> None:
        """Its headless CS2 loads the same GSI cfg: no match session, no fetch from its demo."""
        self.patch(gui.practice, "gsi_auth_ok", return_value=True)
        on_gsi = self.patch(gui.practice, "on_gsi")
        fetch = self.patch(gui.matchfetch, "on_gsi")
        self.patch(gui.cliplock, "recording", return_value=True)
        code, _h, body = self.req("POST", "/api/gsi", b'{"map": {"mode": "competitive"}}')
        self.assertEqual((code, json.loads(body)), (200, {"ok": True, "ignored": "clip"}))
        on_gsi.assert_not_called()
        fetch.assert_not_called()

    def test_writes_need_the_app_token(self) -> None:
        apply = self.patch(gui.gui_data, "apply")
        self.assertEqual(self.post("/api/abort", {}, **{"X-CS2C-App": "wrong"}), (403, {"error": "app token"}))
        code, _h, body = self.req("POST", "/api/abort", b"{}", Origin=f"http://{self.host}")
        self.assertEqual((code, json.loads(body)), (403, {"error": "app token"}), "a page on our origin: no")
        apply.assert_not_called()

    def test_body_checks(self) -> None:
        apply = self.patch(gui.gui_data, "apply")
        self.assertEqual(self.post("/api/rating", raw=b"[1, 2]"), (400, {"error": "bad json"}))
        self.assertEqual(self.post("/api/rating", raw=b"{oops"), (400, {"error": "bad json"}))
        big = str(gui.MAX_BODY + 1)
        self.assertEqual(self.post("/api/rating", raw=b"{}", **{"Content-Length": big}), (413, {"error": "too large"}))
        apply.assert_not_called()

    def test_post_routes(self) -> None:
        apply = self.patch(gui.gui_data, "apply")
        self.assertEqual(self.post("/api/rating?x=1", {"rating": 15000}), (200, {"ok": True}))
        apply.assert_called_once_with("rating", {"rating": 15000})
        self.assertEqual(self.post("/api/abort"), (200, {"ok": True}))
        apply.assert_called_with("abort", {})
        self.assertEqual(self.post("/other", {}), (404, {"error": "not found"}))
        apply.side_effect = gui.gui_data.BadRequest("range")
        self.assertEqual(self.post("/api/rating", {}), (400, {"error": "range"}))
        apply.side_effect = PracticeError("busy", "aim_botz")
        self.assertEqual(self.post("/api/start", {}), (409, {"error": "busy", "detail": "aim_botz"}))
        apply.side_effect = KeyError("bogus")
        self.assertEqual(self.post("/api/bogus", {}), (404, {"error": "not found"}))


class MainTest(unittest.TestCase):
    def test_upkeep_survives_errors(self) -> None:
        class Stop(BaseException):
            pass

        with mock.patch.object(gui, "listen") as listen, mock.patch.object(gui, "time") as t, mock.patch.object(gui, "traceback") as tb, \
                mock.patch.object(gui.practice, "tick", side_effect=[None, RuntimeError("boom")]) as tick, \
                mock.patch.object(gui.practice, "install_gsi") as inst:
            t.sleep.side_effect = [None, None, Stop()]
            with self.assertRaises(Stop):
                gui._upkeep()
        listen.assert_not_called()  # no listener dict: loopback only
        t.sleep.assert_called_with(15)
        self.assertEqual((tick.call_count, inst.call_count, tb.print_exc.call_count), (2, 1, 1))

    def test_settle_holds_the_session_work(self) -> None:
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gui.practice, "DATA", Path(d)), \
                mock.patch.object(gui, "UPKEEP", threading.Lock()), \
                mock.patch.object(gui.practice, "LOCK", threading.RLock()):
            self.assertTrue(gui.settle(wait=1))
            self.assertTrue(gui.UPKEEP.locked())
            held = threading.Event()
            threading.Thread(target=lambda: (gui.practice.LOCK.acquire(), held.set()), daemon=True).start()
            self.assertFalse(held.wait(0.2))  # settle() keeps it
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gui.practice, "DATA", Path(d)), \
                mock.patch.object(gui, "UPKEEP", threading.Lock()):
            with (Path(d) / "starting.lock").open("w") as other:  # a drill start runs
                fcntl.flock(other, fcntl.LOCK_EX)
                self.assertFalse(gui.settle(wait=0.05, poll=0.01))
            self.assertTrue(gui.UPKEEP.locked())  # as an upkeep round would hold it
            self.assertFalse(gui.settle(wait=0.05))

    def test_stop_settles_then_exits(self) -> None:
        for settled, said in ((True, "session work settled"), (False, "still busy, stopping anyway")):
            with mock.patch.object(gui, "settle", return_value=settled), mock.patch.object(gui.os, "_exit") as ex, \
                    mock.patch("builtins.print") as pr:
                gui.stop()
            pr.assert_called_once_with("stopping: " + said, flush=True)
            ex.assert_called_once_with(0)

    def test_main(self) -> None:
        for install in ({"return_value": "/cfg/gsi.cfg"}, {"side_effect": OSError("ro")}):
            with mock.patch("sys.argv", ["coach.gui", "--port", "9999"]), \
                    mock.patch.object(gui, "Server") as srv, mock.patch.object(gui, "threading") as th, \
                    mock.patch.object(gui, "traceback") as tb, \
                    mock.patch.object(gui.practice, "install_gsi", **install), \
                    mock.patch.object(gui, "listen") as listen, \
                    mock.patch.object(gui.practice, "_load_active", return_value={"drill": "dm"}), \
                    mock.patch.object(gui.dmstripstart, "resume") as resume, \
                    mock.patch.object(gui.gui_app, "app_token") as tok, \
                    mock.patch.object(gui, "signal") as sig, mock.patch("builtins.print") as pr:
                gui.main()
                sig.signal.call_args.args[1](15, None)  # SIGTERM: stop() in a thread, serving on
            th.Thread.assert_called_with(target=gui.stop, daemon=True)
            srv.assert_called_once_with(9999)
            srv.return_value.serve_forever.assert_called_once_with()
            tok.assert_called_once_with()
            resume.assert_called_once_with({"drill": "dm"}, gui.practice.MAX_SESSION)
            listen.assert_called_once_with(9999, {})
            th.Thread.assert_any_call(target=gui._upkeep, args=(9999, {}), daemon=True)
            th.Thread.assert_any_call(target=gui.dmwatch.run, args=(gui.practice,), daemon=True)
            th.Thread.assert_any_call(target=gui.dmrequeue.run, args=(gui.practice,), daemon=True)
            self.assertEqual(th.Thread.return_value.start.call_count, 4)
            pr.assert_any_call("cs2-coach API on http://127.0.0.1:9999", flush=True)
            if "side_effect" in install:
                tb.print_exc.assert_called_once_with()
            else:
                pr.assert_any_call("GSI cfg:", "/cfg/gsi.cfg", flush=True)
                tb.print_exc.assert_not_called()


if __name__ == "__main__":
    unittest.main()

"""coach.gui: Host/Origin/token checks, the JSON API routes and the static files.

The server runs on an ephemeral 127.0.0.1 port in a thread (never the real 8765);
web/dist, gui_data and practice are faked.
"""
from __future__ import annotations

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
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)
        self.dist = self.tmp / "dist"
        p = mock.patch.object(gui, "DIST", self.dist)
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
        h = {"Origin": f"http://{self.host}", "X-CS2C-Token": self.srv.token} | headers
        h = {k: v for k, v in h.items() if v is not None}
        body = raw if raw is not None else (None if obj is None else json.dumps(obj).encode())
        code, _h, out = self.req("POST", path, body, **h)
        return code, json.loads(out)

    # --- GET -------------------------------------------------------------

    def test_server_init_hosts_and_token(self) -> None:
        with mock.patch.object(gui.ThreadingHTTPServer, "__init__", return_value=None) as init:
            s = gui.Server(4321)
        init.assert_called_once_with(("127.0.0.1", 4321), gui.Handler)
        self.assertEqual(s.hosts, {"127.0.0.1:4321", "localhost:4321"})
        self.assertGreaterEqual(len(s.token), 24)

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

    def test_static_without_build(self) -> None:
        code, h, body = self.req("GET", "/")
        self.assertEqual((code, body), (503, b"web/dist missing: run `pnpm -C web build`"))
        self.assertEqual(h["Content-Type"], "text/plain; charset=utf-8")

    def test_static_html_gets_the_token(self) -> None:
        (self.dist / "drills").mkdir(parents=True)
        (self.dist / "index.html").write_text("<html><head><title>x</title></head></html>")
        (self.dist / "drills" / "index.html").write_text("<head></head><head>")
        code, h, body = self.req("GET", "/")
        self.assertEqual(code, 200)
        self.assertEqual(h["Content-Type"], "text/html; charset=utf-8")
        meta = f'<meta name="cs2c-token" content="{self.srv.token}">'.encode()
        self.assertEqual(body, b"<html><head>" + meta + b"<title>x</title></head></html>")
        _c, _h, body = self.req("GET", "/drills/")
        self.assertEqual(body, b"<head>" + meta + b"</head><head>", "only the first <head> gets the token")

    def test_static_assets_and_types(self) -> None:
        (self.dist / "assets").mkdir(parents=True)
        (self.dist / "assets" / "app.1a2b.js").write_bytes(b"js")
        (self.dist / "logo.png").write_bytes(b"\x89PNG")
        (self.dist / "blob.xyz").write_bytes(b"?")
        code, h, body = self.req("GET", "/assets/app.1a2b.js")
        self.assertEqual((code, body), (200, b"js"))
        self.assertEqual(h["Content-Type"], "text/javascript; charset=utf-8")
        self.assertEqual(h["Cache-Control"], "public, max-age=31536000, immutable")
        code, h, _b = self.req("GET", "/logo.png")
        self.assertEqual((h["Content-Type"], h["Cache-Control"]), ("image/png", "no-cache"))
        _c, h, _b = self.req("GET", "/blob.xyz")
        self.assertEqual(h["Content-Type"], "application/octet-stream")

    def test_static_missing_and_traversal(self) -> None:
        self.dist.mkdir()
        (self.tmp / "secret.txt").write_text("secret")
        code, h, body = self.req("GET", "/nope.js")
        self.assertEqual((code, body), (404, b"not found"))
        code, _h, body = self.req("GET", "/../secret.txt")
        self.assertEqual((code, body), (404, b"not found"))
        (self.dist / "404.html").write_text("<head>gone")
        code, h, body = self.req("GET", "/../secret.txt")
        self.assertEqual(code, 404)
        self.assertNotIn(b"secret", body)
        self.assertTrue(body.endswith(b"gone"))
        self.assertIn(b"cs2c-token", body)
        self.assertEqual(h["Content-Type"], "text/html; charset=utf-8")

    # --- POST ------------------------------------------------------------

    def test_gsi_post(self) -> None:
        auth = self.patch(gui.practice, "gsi_auth_ok", return_value=False)
        on_gsi = self.patch(gui.practice, "on_gsi")
        # CS2 sends no Origin and no X-CS2C-Token: the body carries its own token.
        code, _h, body = self.req("POST", "/api/gsi", b'{"auth": {"token": "bad"}}')
        self.assertEqual((code, json.loads(body)), (403, {"error": "token"}))
        on_gsi.assert_not_called()
        auth.return_value = True
        code, _h, body = self.req("POST", "/api/gsi", b'{"map": {"name": "aim_botz"}}')
        self.assertEqual((code, json.loads(body)), (200, {"ok": True}))
        on_gsi.assert_called_once_with({"map": {"name": "aim_botz"}})
        code, _h, body = self.req("POST", "/api/gsi", b"not json")
        self.assertEqual((code, json.loads(body)), (400, {"error": "bad json"}))

    def test_origin_and_token_checks(self) -> None:
        apply = self.patch(gui.gui_data, "apply")
        self.assertEqual(self.post("/api/abort", {}, Origin=None), (403, {"error": "origin"}))
        self.assertEqual(self.post("/api/abort", {}, Origin="http://evil.example"), (403, {"error": "origin"}))
        self.assertEqual(self.post("/api/abort", {}, **{"X-CS2C-Token": "wrong"}), (403, {"error": "token"}))
        code, _h, body = self.req("POST", "/api/abort", b"{}", Origin=f"http://{self.host}")
        self.assertEqual((code, json.loads(body)), (403, {"error": "token"}))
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

    def test_main(self) -> None:
        for install in ({"return_value": "/cfg/gsi.cfg"}, {"side_effect": OSError("ro")}):
            with mock.patch("sys.argv", ["coach.gui", "--port", "9999"]), \
                    mock.patch.object(gui, "Server") as srv, mock.patch.object(gui, "threading") as th, \
                    mock.patch.object(gui, "traceback") as tb, \
                    mock.patch.object(gui.practice, "install_gsi", **install), \
                    mock.patch.object(gui, "listen") as listen, \
                    mock.patch.object(gui.gui_app, "app_token") as tok, \
                    mock.patch("builtins.print") as pr:
                gui.main()
            srv.assert_called_once_with(9999)
            srv.return_value.serve_forever.assert_called_once_with()
            tok.assert_called_once_with()
            listen.assert_called_once_with(9999, srv.return_value.token, {})
            th.Thread.assert_called_once_with(target=gui._upkeep, args=(9999, srv.return_value.token, {}),
                                              daemon=True)
            th.Thread.return_value.start.assert_called_once_with()
            pr.assert_any_call("cs2-coach GUI on http://127.0.0.1:9999", flush=True)
            if "side_effect" in install:
                tb.print_exc.assert_called_once_with()
            else:
                pr.assert_any_call("GSI cfg:", "/cfg/gsi.cfg", flush=True)
                tb.print_exc.assert_not_called()


if __name__ == "__main__":
    unittest.main()

"""coach.gui_app and the app's side of coach.gui: the app token, the phone-facing listeners,
the app routes (state, match, replay, radar, video with Range).

Servers run on ephemeral 127.0.0.1 ports; a "remote" one is a loopback server marked remote.
"""
from __future__ import annotations

import gzip
import http.client
import json
import subprocess
import threading
from pathlib import Path
from unittest import mock

import pytest

from coach import gui, gui_app, roundclips


@pytest.fixture(autouse=True)
def _files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gui_app, "APP_TOKEN", tmp_path / "data" / "app_token")
    monkeypatch.setattr(gui_app, "APP_HOSTS", tmp_path / "data" / "app_hosts")
    monkeypatch.setattr(gui_app, "MATCHES", tmp_path / "matches")


@pytest.fixture
def server():
    made = []

    def make(remote: bool = False) -> gui.Server:
        srv = gui.Server(0)
        srv.remote = remote
        srv.hosts = {f"127.0.0.1:{srv.server_address[1]}"}
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        made.append(srv)
        return srv

    yield make
    for s in made:
        s.shutdown()
        s.server_close()


def req(srv: gui.Server, method: str, path: str, body: bytes | None = None, **headers: str):
    port = srv.server_address[1]
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        c.request(method, path, body=body, headers={"Host": f"127.0.0.1:{port}"} | headers)
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()


def app(**h: str) -> dict:
    return {"X-CS2C-App": gui_app.app_token()} | h


def test_token_is_made_once_and_private() -> None:
    t = gui_app.app_token()
    assert len(t) >= 32 and gui_app.app_token() == t
    assert gui_app.APP_TOKEN.stat().st_mode & 0o777 == 0o600
    assert gui_app.token_ok(t) and not gui_app.token_ok("x") and not gui_app.token_ok(None)


def test_app_hosts_from_file_or_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(cmd, **_k):
        out = {"route": "default via 192.168.1.1 dev enp6s0 proto static",
               "wg0": "4: wg0 inet 10.8.0.1/24 scope global wg0",
               "enp6s0": "2: enp6s0 inet 192.168.1.43/24 brd x\n2: enp6s0 inet 10.8.0.1/24 dup"}
        return subprocess.CompletedProcess(cmd, 0, out["route" if "route" in cmd else cmd[-1]])

    monkeypatch.setattr(gui_app.subprocess, "run", run)
    assert gui_app.app_hosts() == ["10.8.0.1", "192.168.1.43"]
    monkeypatch.setattr(gui_app.subprocess, "run",
                        lambda cmd, **_k: subprocess.CompletedProcess(cmd, 0, "default via x" if "route" in cmd else ""))
    assert gui_app.app_hosts() == []  # no default route device, no wg0 address
    monkeypatch.setattr(gui_app.subprocess, "run", mock.Mock(side_effect=OSError))
    assert gui_app.app_hosts() == []
    gui_app.APP_HOSTS.parent.mkdir(parents=True)
    gui_app.APP_HOSTS.write_text("# phone\n10.8.0.1\n\n")
    assert gui_app.app_hosts() == ["10.8.0.1"]


def test_slim_match_and_video(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    s = gui_app.slim({"plan": 1, "matches": [{"map": "de_x", "paths": [1], "throws": []}]})
    assert s == {"plan": 1, "matches": [{"map": "de_x", "_heavy": ["paths", "throws"]}]}
    assert gui_app.slim({})["matches"] == []
    gui_app.MATCHES.mkdir()
    (gui_app.MATCHES / "m1.json").write_text('{"map": "de_x"}')
    (gui_app.MATCHES / "bad.json").write_text("{")
    assert gui_app.match("m1") == {"map": "de_x", "_id": "m1"}
    assert gui_app.match("bad") is None and gui_app.match("../x") is None and gui_app.match("none") is None
    monkeypatch.setattr(gui_app.sessionreview, "REVIEWS", tmp_path / "rev")
    (tmp_path / "rev").mkdir()
    mkv = tmp_path / "v.mkv"
    for i, video in (("1", str(mkv)), ("2", None), ("3", str(tmp_path / "v.txt"))):
        (tmp_path / "rev" / f"{i}.json").write_text(json.dumps({"video": video}))
    (tmp_path / "rev" / "4.json").write_text("{")
    assert gui_app.video("1") is None  # not on disk
    mkv.write_bytes(b"x")
    (tmp_path / "v.txt").write_bytes(b"x")
    assert gui_app.video("1") == mkv
    assert [gui_app.video(i) for i in ("2", "3", "4", "5", "../1")] == [None] * 5


def test_byte_range() -> None:
    br = gui_app.byte_range
    assert br("bytes=0-9", 100) == (0, 9)
    assert br("bytes=90-", 100) == (90, 99)
    assert br("bytes=-10", 100) == (90, 99)
    assert br("bytes=-500", 100) == (0, 99)
    assert br("bytes=5-500", 100) == (5, 99)
    assert br("bytes=50-10", 100) is None
    assert br("bytes=-", 100) is None and br("items=0-1", 100) is None and br(None, 100) is None
    assert br("bytes=0-1", 0) is None


def test_remote_listener_needs_the_app_token(server) -> None:
    srv = server(remote=True)
    with mock.patch.object(gui.gui_data, "state", return_value={"x": 1}):
        assert req(srv, "GET", "/api/state")[0] == 403
        code, _h, body = req(srv, "GET", "/api/state", **app())
    assert (code, json.loads(body)) == (200, {"x": 1})
    assert req(srv, "GET", "/api/state", **{"X-CS2C-App": "wrong"})[0] == 403
    assert req(srv, "POST", "/api/rating", b"{}")[0] == 403
    with mock.patch.object(gui.practice, "on_gsi") as gsi, mock.patch.object(gui.gui_data, "apply") as apply:
        code, _h, body = req(srv, "POST", "/api/gsi", b"{}", **app())  # no GSI from the phone: an action
    gsi.assert_not_called()
    apply.assert_called_once_with("gsi", {})


def test_app_posts_without_origin(server) -> None:
    srv = server()
    with mock.patch.object(gui.gui_data, "apply") as apply:
        code, _h, body = req(srv, "POST", "/api/suggestion", b'{"id": "1-0"}', **app())
        assert (code, json.loads(body)) == (200, {"ok": True})
        apply.assert_called_once_with("suggestion", {"id": "1-0"})
        assert req(srv, "POST", "/api/suggestion", b"{}", **{"X-CS2C-App": "nope"})[0] == 403


def test_app_routes(server, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    srv = server()
    monkeypatch.setattr(gui.gui_data, "state", lambda: {"matches": [{"_id": "m1", "paths": []}]})
    code, h, body = req(srv, "GET", "/api/app/state")
    assert code == 200 and json.loads(body)["matches"] == [{"_id": "m1", "_heavy": ["paths"]}]
    assert h["Cache-Control"] == "no-store"
    monkeypatch.setattr(gui_app.radar, "overviews", lambda: {"de_x": {"scale": 4}})
    assert json.loads(req(srv, "GET", "/api/radar")[2]) == {"de_x": {"scale": 4}}
    png = tmp_path / "de_x.png"
    png.write_bytes(b"PNG")
    monkeypatch.setattr(gui_app.radar, "image", lambda n: png if n == "de_x" else None)
    code, h, body = req(srv, "GET", "/api/radar/de_x.png")
    assert (code, body, h["Content-Type"], h["Cache-Control"]) == (200, b"PNG", "image/png", "max-age=86400")
    assert req(srv, "GET", "/api/radar/de_y.png")[0] == 404
    assert req(srv, "GET", "/api/radar/de_x")[0] == 404  # not a route: the API's 404
    gui_app.MATCHES.mkdir()
    (gui_app.MATCHES / "m1.json").write_text('{"map": "de_x"}')
    assert json.loads(req(srv, "GET", "/api/match/m1")[2]) == {"map": "de_x", "_id": "m1"}
    assert req(srv, "GET", "/api/match/m2")[0] == 404
    loads = []
    monkeypatch.setattr(gui_app.replay, "load", lambda i, m: loads.append((i, m)) or (gzip.compress(b"{}") if m else None))
    code, h, body = req(srv, "GET", "/api/replay/m1")
    assert (code, h["Content-Encoding"], gzip.decompress(body)) == (200, "gzip", b"{}")
    assert req(srv, "GET", "/api/replay/m2")[0] == 404
    assert loads == [("m1", {"map": "de_x", "_id": "m1"}), ("m2", None)]
    assert req(srv, "GET", "/api/video/1")[0] == 404
    assert req(srv, "GET", "/api/nope/1")[0] == 404
    assert req(srv, "GET", "/api/a/b/c")[0] == 404


def test_the_phones_state_is_packed_and_nothing_twice(server, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    srv, big = server(), {"matches": [], "reviews": ["the same words again"] * 500}
    monkeypatch.setattr(gui.gui_data, "state", lambda: big)
    code, h, plain = req(srv, "GET", "/api/app/state")
    assert (code, "Content-Encoding" in h, json.loads(plain)) == (200, False, big)
    code, h, body = req(srv, "GET", "/api/app/state", **{"Accept-Encoding": "gzip"})
    assert (code, h["Content-Encoding"], gzip.decompress(body)) == (200, "gzip", plain)
    assert len(body) == int(h["Content-Length"]) < len(plain) / 10
    replay = gzip.compress(bytes(range(256)) * 20, 0)
    monkeypatch.setattr(gui_app.replay, "load", lambda _i, _m: replay)
    assert req(srv, "GET", "/api/replay/m1", **{"Accept-Encoding": "gzip"})[2] == replay  # packed on disk
    png = tmp_path / "x.png"
    png.write_bytes(bytes(5000))
    monkeypatch.setattr(gui_app.radar, "image", lambda _n: png)
    assert req(srv, "GET", "/api/radar/x.png", **{"Accept-Encoding": "gzip"})[2] == bytes(5000)


def test_video_streams_with_ranges(server, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    srv = server()
    f = tmp_path / "s.mkv"
    data = bytes(range(256)) * 2000  # 512000 bytes: two chunks
    f.write_bytes(data)
    monkeypatch.setattr(gui_app, "video", lambda i: f)
    code, h, body = req(srv, "GET", "/api/video/1")
    assert (code, h["Content-Type"], h["Accept-Ranges"], body) == (200, "video/x-matroska", "bytes", data)
    code, h, body = req(srv, "GET", "/api/video/1", Range="bytes=10-19")
    assert (code, h["Content-Range"], body) == (206, f"bytes 10-19/{len(data)}", data[10:20])


def test_clip_route_streams_the_recorded_mkv(server, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    srv = server()
    monkeypatch.setattr(roundclips, "CLIPS", tmp_path / "clips")
    (tmp_path / "clips" / "m1").mkdir(parents=True)
    (tmp_path / "clips" / "m1" / "7.mkv").write_bytes(b"0123456789")
    code, h, body = req(srv, "GET", "/api/clip/m1/7", Range="bytes=2-4")
    assert (code, h["Content-Type"], body) == (206, "video/x-matroska", b"234")
    for bad in ("/api/clip/m1/8", "/api/clip/m1/x", "/api/clip/../7", "/api/clip/m1/7/x"):
        assert req(srv, "GET", bad)[0] == 404
    assert gui_app.route("/api/clip/m1/8") == (404, b'{"error":"clip"}', "application/json", {})


def test_send_file_stops_on_a_dropped_or_short_file(tmp_path: Path) -> None:
    f = tmp_path / "s.webm"
    f.write_bytes(b"abc")
    h = mock.Mock(headers={})
    h.wfile.write.side_effect = BrokenPipeError
    gui_app.send_file(h, f)
    h.wfile.write.assert_called_once_with(b"abc")
    h = mock.Mock(headers={})
    with mock.patch.object(Path, "stat", return_value=mock.Mock(st_size=10)):  # shrank while sent
        gui_app.send_file(h, f)
    h.wfile.write.assert_called_once_with(b"abc")


def test_listen_binds_each_new_host(monkeypatch: pytest.MonkeyPatch) -> None:
    made = []

    def srv(port, addr):
        if addr == "10.9.9.9":
            raise OSError("not up")
        made.append((port, addr))
        return mock.Mock()

    monkeypatch.setattr(gui, "Server", srv)
    monkeypatch.setattr(gui.gui_app, "app_hosts", lambda: ["127.0.0.1", "10.8.0.1", "10.9.9.9", "192.168.1.43"])
    up: dict = {"192.168.1.43": object()}
    with mock.patch.object(gui, "threading") as th, mock.patch("builtins.print") as pr:
        gui.listen(8765, up)
    assert made == [(8765, "10.8.0.1")] and set(up) == {"192.168.1.43", "10.8.0.1"}
    th.Thread.assert_called_once_with(target=up["10.8.0.1"].serve_forever, daemon=True)
    pr.assert_called_once_with("cs2-coach app API on http://10.8.0.1:8765", flush=True)


def test_upkeep_listens_and_remote_hosts(monkeypatch: pytest.MonkeyPatch) -> None:
    class Stop(BaseException):
        pass

    with mock.patch.object(gui, "listen") as listen, mock.patch.object(gui, "time") as t, \
            mock.patch.object(gui.practice, "tick"), mock.patch.object(gui.practice, "install_gsi"), \
            mock.patch.object(gui.matchfetch, "upkeep"):
        t.sleep.side_effect = [None, Stop()]
        with pytest.raises(Stop):
            gui._upkeep(8765, {})
    listen.assert_called_once_with(8765, {})
    with mock.patch.object(gui.ThreadingHTTPServer, "__init__", return_value=None):
        s = gui.Server(8765, "10.8.0.1")
    assert (s.hosts, s.remote) == ({"10.8.0.1:8765"}, True)

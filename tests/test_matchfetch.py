"""coach.matchfetch: share codes, the token file, the helper protocol, fetch, triggers, login.

conftest points every path at a temp dir; Steam is a fake helper script or a fake helper()."""
from __future__ import annotations

import bz2
import io
import json
import stat
import time
from pathlib import Path
from unittest import mock

import pytest

from coach import matchfetch as M

KNOWN = "CSGO-GADqf-jjyJ8-cSP2r-smZRo-TO2xK"  # the reference decoder's example (globaloffensive-sharecode)


# ---- share codes

def test_decode_sharecode_matches_the_reference() -> None:
    want = {"matchId": "3230642215713767580", "outcomeId": "3230647599455273103", "token": "55788"}
    assert M.decode_sharecode(KNOWN) == want
    assert M.decode_sharecode(f"steam://rungame/730/76561202255233023/+csgo_download_match%20{KNOWN}") == want
    assert M.decode_sharecode("CSGO-L9EPm-Avu8Z-rYd8r-nfJ93-o2KzP") == {
        "matchId": "6916668799998281451", "outcomeId": "1731931402328478939", "token": "34852"}


@pytest.mark.parametrize("bad", ["nope", "CSGO-GADqf-jjyJ8-cSP2r-smZRo-TO2x", "CSGO-GADqf-jjyJ8-cSP2r-smZRo-TO2xKK",
                                 "CSGO-IIIII-AAAAA-AAAAA-AAAAA-AAAAA", "CSGO-99999-99999-99999-99999-99999"])
def test_decode_sharecode_refuses(bad: str) -> None:
    with pytest.raises(ValueError):
        M.decode_sharecode(bad)


# ---- token and state

def test_token_file_is_owner_only_and_clears_expired() -> None:
    assert (M.token(), M.token_state()) == (None, "missing")
    M.save_state({"expired": True, "x": 1})
    M.save_token("tok")
    assert stat.S_IMODE(M.TOKEN.stat().st_mode) == 0o600
    assert (M.token(), M.token_state(), M.load_state()) == ("tok", "ok", {"x": 1})
    M.save_state({"expired": True})
    assert M.token_state() == "expired"
    M.TOKEN.write_text("  \n")
    assert M.token() is None


def test_load_state_survives_bad_files() -> None:
    assert M.load_state() == {}
    M.DATA.mkdir()
    M.STATE.write_text("{bad")
    assert M.load_state() == {}
    M.STATE.write_text("[1]")
    assert M.load_state() == {}


def test_cs2_running() -> None:
    with mock.patch.object(M.subprocess, "run", return_value=mock.Mock(returncode=0)) as run:
        assert M.cs2_running()
    run.assert_called_once_with(["pgrep", "-x", "cs2"], check=False, capture_output=True)


# ---- helper protocol (a fake helper script in node)

FAKE = """
import { readLines } from %s
const lines = readLines(process.stdin)
const req = JSON.parse((await lines.next()).value)
console.log(JSON.stringify({ cmd: process.argv[2], req }))
console.log('not json')
if (req.ask) { console.log(JSON.stringify({ need: 'code' })); console.log(JSON.stringify({ code: (await lines.next()).value })) }
if (req.hang) await new Promise((r) => setTimeout(r, 10000))
process.exit(0)  // like helper.mjs: stdin stays open
"""


@pytest.fixture
def fake_helper(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    lib = Path(M.__file__).resolve().parent.parent / "tools" / "matchfetch" / "lib.mjs"
    f = tmp_path / "fake.mjs"
    f.write_text(FAKE % json.dumps(lib.as_uri()))
    monkeypatch.setattr(M, "HELPER", f)
    monkeypatch.setattr(M, "IDLE", [])
    return f


def test_helper_talks_json_lines(fake_helper: Path) -> None:
    seen = []

    def on(row: dict, p: object) -> None:
        seen.append(row)
        if row.get("need"):
            p.stdin.write("123\n")  # type: ignore[attr-defined]
            p.stdin.flush()  # type: ignore[attr-defined]

    rows = M.helper("matches", {"token": "t", "ask": True}, on)
    assert rows == seen == [{"cmd": "matches", "req": {"token": "t", "ask": True}}, {"need": "code"}, {"code": "123"}]
    assert M.helper("login", {"qr": True})[0]["cmd"] == "login"


def test_helper_is_killed_after_its_limit(fake_helper: Path) -> None:
    t = time.time()
    assert M.helper("matches", {"hang": True}, limit=0.5)[0]["req"] == {"hang": True}
    assert time.time() - t < 5


def test_helper_without_node(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(M, "IDLE", ["/nonexistent/nice"])
    assert M.helper("matches", {})[0]["error"].startswith("node: ")


# ---- downloads

def test_have_looks_at_demos_and_reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(M, "DEMOS", tmp_path / "demos")
    monkeypatch.setattr(M, "MATCHES", tmp_path / "matches")
    assert not M.have("123")
    (tmp_path / "demos").mkdir()
    (tmp_path / "matches").mkdir()
    (tmp_path / "demos" / "match730_0000123_5_1.dem").write_bytes(b"")
    (tmp_path / "matches" / "0000456_9.json").write_text("{}")
    assert M.have("123") and M.have("456") and not M.have("789")


class Resp(io.BytesIO):
    def __exit__(self, *a: object) -> None:
        self.close()


def test_download_unpacks_bz2_into_demos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(M, "DEMOS", tmp_path / "demos")
    body = b"PBDEMS2\0" + b"x" * 3_000_000
    with mock.patch.object(M.urllib.request, "urlopen", return_value=Resp(bz2.compress(body))) as op:
        f = M.download("http://replay129.valve.net/730/0031_77.dem.bz2")
    op.assert_called_once_with("http://replay129.valve.net/730/0031_77.dem.bz2", timeout=60)
    assert f == tmp_path / "demos" / "0031_77.dem" and f.read_bytes() == body
    with mock.patch.object(M.urllib.request, "urlopen", return_value=Resp(b"plain")):
        assert M.download("http://x/730/1_2.dem").read_bytes() == b"plain"  # type: ignore[union-attr]


def test_download_gone_or_broken_leaves_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    monkeypatch.setattr(M, "DEMOS", tmp_path / "demos")
    with mock.patch.object(M.urllib.request, "urlopen", side_effect=OSError("HTTP 404")):
        assert M.download("http://x/730/1_2.dem.bz2") is None
    with mock.patch.object(M.urllib.request, "urlopen", return_value=Resp(b"not bz2")):
        assert M.download("http://x/730/1_2.dem.bz2") is None
    assert list((tmp_path / "demos").iterdir()) == []
    assert "download failed" in capsys.readouterr().out


# ---- fetch

@pytest.fixture
def gc(monkeypatch: pytest.MonkeyPatch) -> mock.Mock:
    """helper() answers from gc.runs (one list of rows per call); CS2 closed; downloads faked."""
    g = mock.Mock(runs=[], reqs=[])

    def fake(cmd: str, req: dict, on_row: object = None, limit: float = 0) -> list[dict]:
        g.reqs.append((cmd, req))
        return g.runs.pop(0)

    monkeypatch.setattr(M, "helper", fake)
    monkeypatch.setattr(M, "cs2_running", lambda: False)
    monkeypatch.setattr(M, "have", lambda mid: mid == "old")
    monkeypatch.setattr(M, "download", lambda url: None if "gone" in url else Path("/d") / url.rsplit("/", 1)[-1].removesuffix(".bz2"))
    return g


def match(mid: str, url: str) -> dict:
    return {"matchid": mid, "reservation": "r", "url": url, "time": 1}


def test_fetch_skips_without_token_or_when_expired(gc: mock.Mock) -> None:
    M.save_state({"pending": True})
    assert M.fetch() == {"skip": "no token"}
    assert M.load_state() == {}
    M.save_token("t")
    M.save_state({"expired": True})
    assert M.fetch(share={"matchId": "1"}) == {"skip": "expired"}
    assert M.load_state()["codes"] == [{"matchId": "1"}]  # kept for after the next login
    assert gc.reqs == []


def test_fetch_waits_while_cs2_runs(gc: mock.Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    M.save_token("t")
    monkeypatch.setattr(M, "cs2_running", lambda: True)
    assert M.fetch() == {"skip": "cs2 running"}
    assert not M.load_state().get("pending")
    assert M.fetch(force=True) == {"skip": "cs2 running"}
    assert M.load_state()["pending"] is True
    assert gc.reqs == []


def test_fetch_downloads_new_demos_and_queued_codes(gc: mock.Mock) -> None:
    M.save_token("t")
    M.save_state({"pending": True, "codes": [{"matchId": "9"}]})
    gc.runs = [[{"token": "t2"}, {"matches": [match("new", "http://r/730/new_r.dem.bz2"), match("old", "http://r/730/old.dem.bz2"),
                                             match("nourl", ""), match("", "http://r/x"), match("x", "http://r/gone.dem.bz2")]}],
               [{"error": "flaky"}, {"matches": [match("c", "http://r/730/c_r.dem.bz2")]}]]
    out = M.fetch()
    assert out == {"new": ["new_r.dem", "c_r.dem"], "seen": 6, "error": "flaky"}
    assert gc.reqs == [("matches", {"token": "t"}), ("matches", {"token": "t2", "share": {"matchId": "9"}})]
    st = M.load_state()
    assert M.token() == "t2" and "pending" not in st and "codes" not in st and st["result"]["new"] == out["new"]
    assert M.fetch() == {"skip": "recent"}  # the GC at most every MIN_GAP unless due
    gc.runs = [[{"matches": []}]]
    assert M.fetch(force=True) == {"new": [], "seen": 0}


def test_fetch_busy_keeps_it_due(gc: mock.Mock) -> None:
    M.save_token("t")
    M.save_state({"pending": True, "codes": [{"matchId": "9"}]})
    gc.runs = [[{"busy": 730}]]
    assert M.fetch() == {"new": [], "busy": 730}
    st = M.load_state()
    assert st["pending"] and st["codes"] == [{"matchId": "9"}] and len(gc.reqs) == 1


def test_fetch_expired_token_and_a_failed_code(gc: mock.Mock) -> None:
    M.save_token("t")
    M.save_state({"codes": [{"matchId": "1"}, {"matchId": "2"}]})
    gc.runs = [[{"matches": []}], [{"matches": []}], [{"busy": True}]]
    M.fetch()
    assert M.load_state()["codes"] == [{"matchId": "2"}]  # the first one done, the second one again later
    gc.runs = [[{"error": "AccessDenied", "expired": True}]]
    assert M.fetch() == {"new": [], "error": "AccessDenied", "expired": True}
    assert M.token_state() == "expired"


# ---- triggers

def test_on_gsi_marks_a_finished_match_due(monkeypatch: pytest.MonkeyPatch) -> None:
    def due() -> bool:
        return bool(M.load_state().get("pending"))

    M.on_gsi({"map": {"phase": "live", "mode": "competitive"}})
    M.on_gsi({"map": {"phase": "gameover", "mode": "deathmatch"}})
    M.on_gsi({})
    assert not due()
    M.DATA.mkdir()
    M.ACTIVE.write_text(json.dumps({"drill": "spray"}))  # a drill on our server
    M.on_gsi({"map": {"phase": "gameover", "mode": "competitive"}})
    assert not due()
    M.ACTIVE.write_text(json.dumps({"drill": "match"}))
    M.on_gsi({"map": {"phase": "gameover", "mode": "premier"}})
    assert due()
    save = mock.Mock()
    monkeypatch.setattr(M, "save_state", save)
    M.ACTIVE.unlink()
    M.on_gsi({"map": {"phase": "gameover", "mode": "competitive"}})
    save.assert_not_called()  # already due: no write per GSI post


def test_upkeep_starts_ingest_once_cs2_is_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    running = [True]
    monkeypatch.setattr(M, "cs2_running", lambda: running[0])
    run = mock.Mock()
    monkeypatch.setattr(M.subprocess, "run", run)
    assert not M.upkeep()  # nothing due
    M.save_state({"pending": True})
    assert not M.upkeep()  # no token
    M.save_token("t")
    assert not M.upkeep()  # CS2 runs
    running[0] = False
    assert M.upkeep()
    assert not M.upkeep()  # just kicked
    run.assert_called_once_with(["systemctl", "--user", "start", "--no-block", "cs2-coach-ingest.service"],
                                check=False, capture_output=True)


# ---- login

def test_qr_images() -> None:
    assert M.qr_svg("https://s.team/q/1/1").startswith("data:image/svg+xml;base64,")
    assert "█" in M.qr_text("https://s.team/q/1/1") or "▀" in M.qr_text("https://s.team/q/1/1")
    with mock.patch.object(M.subprocess, "run", side_effect=OSError):
        assert (M.qr_svg("u"), M.qr_text("u")) == ("", "u")
    with mock.patch.object(M.subprocess, "run", return_value=mock.Mock(stdout=b"")):
        assert M.qr_svg("u") == ""
    with mock.patch.object(M.subprocess, "run", return_value=mock.Mock(stdout="")):
        assert M.qr_text("u") == "u"


def test_end_stores_only_the_token() -> None:
    assert M._end([{"qr": "u"}, {"token": "tok", "account": "kuhy"}]) is None
    assert M.TOKEN.read_text() == "tok"
    assert M._end([{"error": "timeout"}]) == "timeout"
    assert M._end([]) == "no token"


def scripted(monkeypatch: pytest.MonkeyPatch, rows: list[dict]) -> mock.Mock:
    p = mock.Mock()

    def fake(cmd: str, req: dict, on_row: object = None, limit: float = 0) -> list[dict]:
        p.req = req
        for r in rows:
            on_row(r, p)  # type: ignore[operator]
        return rows

    monkeypatch.setattr(M, "helper", fake)
    monkeypatch.setattr(M, "qr_text", lambda u: f"[{u}]")
    monkeypatch.setattr(M, "qr_svg", lambda u: f"svg:{u}")
    return p


def test_login_cli_qr(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    p = scripted(monkeypatch, [{"qr": "u1"}, {"scanned": True}, {"token": "SECRET-T"}])
    assert M.login_cli() == 0
    out = capsys.readouterr().out
    assert p.req == {"qr": True} and "[u1]" in out and "Approve" in out and "Logged in" in out and "SECRET-T" not in out
    scripted(monkeypatch, [{"error": "timeout"}])
    assert M.login_cli() == 1
    assert "login failed: timeout" in capsys.readouterr().out


def test_login_cli_password(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    p = scripted(monkeypatch, [{"need": "approve"}, {"need": "code"}, {"other": 1}, {"token": "tok"}])
    asked = iter([" kuhy ", "ABCDE"])
    assert M.login_cli(True, ask=lambda _q: next(asked), secret=lambda _q: "pw") == 0
    assert p.req == {"account": "kuhy", "password": "pw"}
    p.stdin.write.assert_called_once_with("ABCDE\n")
    assert "pw" not in M.TOKEN.read_text() and "pw" not in capsys.readouterr().out


class SyncThread:
    def __init__(self, target: object, daemon: bool) -> None:
        self.target = target

    def start(self) -> None:
        self.target()  # type: ignore[operator]


def test_gui_login(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(M.threading, "Thread", SyncThread)
    states = []
    scripted(monkeypatch, [{"qr": "u1"}, {"other": 1}, {"scanned": True}, {"token": "tok"}])
    real = M.helper

    def spy(*a: object, **kw: object) -> list[dict]:
        rows = real(*a, **kw)
        states.append(dict(M._LOGIN))
        return rows

    monkeypatch.setattr(M, "helper", spy)
    M.start_login()
    assert states[0]["state"] == "scanned" and states[0]["qr"] == "svg:u1"
    assert M.status()["login"]["state"] == "ok" and "qr" not in M._LOGIN and M.token_state() == "ok"
    scripted(monkeypatch, [{"error": "timeout"}])
    M.start_login()
    assert M._LOGIN["state"] == "error" and M._LOGIN["error"] == "timeout"
    M._LOGIN["state"] = "waiting"
    M.start_login()  # one login at a time
    assert M._LOGIN["state"] == "waiting"


def test_status() -> None:
    assert M.status() == {"token": "missing", "login": {"state": "idle"}, "due": False, "last": None}
    M.save_state({"codes": [{}], "result": {"new": []}})
    assert M.status()["due"] and M.status()["last"] == {"new": []}


# ---- CLI

def test_main(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    login = mock.Mock(return_value=0)
    monkeypatch.setattr(M, "login_cli", login)
    fetch = mock.Mock(return_value={"new": []})
    monkeypatch.setattr(M, "fetch", fetch)
    assert M.main(["login", "--password"]) == 0
    login.assert_called_once_with(True)
    assert M.main(["status"]) == 0
    assert json.loads(capsys.readouterr().out)["token"] == "missing"
    assert M.main(["code", "nope"]) == 2
    assert M.main(["code", KNOWN]) == 0
    fetch.assert_called_with(force=True, share=M.decode_sharecode(KNOWN))
    assert M.main(["fetch", "--force"]) == 0
    fetch.assert_called_with(force=True)
    fetch.return_value = {"error": "x"}
    assert M.main(["fetch"]) == 1

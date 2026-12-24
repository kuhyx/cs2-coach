"""coach.matchfetch: share codes, the token file, the helper protocol, fetch, triggers (login: test_steamlogin).

conftest points every path at a temp dir; Steam is a fake helper script or a fake helper()."""
from __future__ import annotations

import bz2
import io
import json
import stat
from pathlib import Path
from unittest import mock

import pytest

from coach import matchfetch as M
from coach import steamlogin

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
    with mock.patch.object(M.cs2procs, "his", return_value=["7"]):
        assert M.cs2_running()
    with mock.patch.object(M.cs2procs, "his", return_value=[]):  # only the clip recorder's CS2
        assert not M.cs2_running()


# ---- helper protocol (a fake helper script in node)

FAKE = """
import { readLines } from %s
const lines = readLines(process.stdin)
const req = JSON.parse((await lines.next()).value)
console.log(JSON.stringify({ cmd: process.argv[2], req }))
console.log('not json')
if (req.ask) { console.log(JSON.stringify({ need: 'code' })); console.log(JSON.stringify({ code: (await lines.next()).value })) }
if (req.hang) { await new Promise((r) => setTimeout(r, 10000)); console.log(JSON.stringify({ hung: true })) }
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


def test_helper_is_killed_after_its_limit(fake_helper: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The limit runs out here once the helper has answered: on a busy PC node alone takes over 0.5 s to start."""
    timer = mock.Mock()
    monkeypatch.setattr(M, "threading", mock.Mock(Timer=timer))
    rows = M.helper("matches", {"hang": True}, lambda row, p: timer.call_args.args[1](), limit=0.5)
    assert rows == [{"cmd": "matches", "req": {"hang": True}}]  # killed: no "hung" row
    timer.assert_called_once_with(0.5, mock.ANY)
    timer.return_value.start.assert_called_once_with()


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


HAVE = M.have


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


def test_download_dates_the_demo_when_played(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(M, "DEMOS", tmp_path / "demos")
    with mock.patch.object(M.urllib.request, "urlopen", return_value=Resp(b"plain")):
        f = M.download("http://x/730/1_2.dem", 1_700_000_000)
    assert f is not None and f.stat().st_mtime == 1_700_000_000
    M.dated(tmp_path / "none.dem", 5)  # no demo, nothing to date
    M.dated(f, 0)  # no match time: left alone
    assert f.stat().st_mtime == 1_700_000_000


def test_fetch_knows_a_demo_by_its_url_name(gc: mock.Mock, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The match id is not in the demo's name: the URL's name is (every fetch downloaded them again)."""
    monkeypatch.setattr(M, "DEMOS", tmp_path / "demos")
    monkeypatch.setattr(M, "MATCHES", tmp_path / "matches")
    monkeypatch.setattr(M, "have", HAVE)
    (tmp_path / "demos").mkdir()
    dem = tmp_path / "demos" / "0038_08.dem"
    dem.write_bytes(b"")
    M.save_token("t")
    gc.runs = [[{"matches": [match("3230642215713767580", "http://r/730/0038_08.dem.bz2") | {"time": 1_700_000_000}]}]]
    assert M.fetch() == {"new": [], "seen": 1}
    assert dem.stat().st_mtime == 1_700_000_000  # dated when played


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
    monkeypatch.setattr(M, "download", lambda url, played=0: None if "gone" in url else Path("/d") / M.demo_name(url))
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
    # Valve's record of each real match (coach.gamecredit), and how far back his own list reaches
    assert st["valve"]["new"] == {"matchid": "new", "time": 1, "demo": "new_r"}
    assert st["valve"]["nourl"]["demo"] == "" and "" not in st["valve"] and "c" in st["valve"]
    assert st["valve_seen"]["oldest"] == 0  # fewer than LIST_FULL: every match he played
    assert M.fetch() == {"skip": "recent"}  # the GC at most every MIN_GAP unless due
    gc.runs = [[{"matches": []}]]
    assert M.fetch(force=True) == {"new": [], "seen": 0}
    assert M.load_state()["valve_seen"] == st["valve_seen"]  # an empty list judges nothing
    gc.runs = [[{"matches": [{**match(str(i), ""), "time": 100 + i} for i in range(M.LIST_FULL)]}]]
    M.fetch(force=True)
    st = M.load_state()
    assert st["valve_seen"]["oldest"] == 100 and len(st["valve"]) == 5 + M.LIST_FULL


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


def test_status() -> None:
    assert M.status() == {"token": "missing", "due": False, "last": None}
    M.save_state({"codes": [{}], "result": {"new": []}})
    assert M.status()["due"] and M.status()["last"] == {"new": []}


# ---- CLI

def test_main(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    login = mock.Mock(return_value=0)
    monkeypatch.setattr(steamlogin, "login_cli", login)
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

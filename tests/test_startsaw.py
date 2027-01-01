"""coach.startsaw: what CS2's posts and the server's console say of a start (review 1798830694)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import history, peekserver, reviewgate, startsaw

T0 = 1798830694.1
# kuhy's failed start of 2027-01-01 (server console): the command line, GOTV and two bots, nobody else
QUIET = """01/01 20:11:26 [CommandLine] +sv_password <protected> +tv_advertise_watchable <protected>
01/01 20:11:31 ClientPutInServer create new player controller [SourceTV]
01/01 20:11:31 ClientPutInServer create new player controller [Squad]
01/01 20:11:31 "Squad<1><BOT><Unassigned>" ChangeTeam() CTMDBG , team 0, req team 2
01/01 20:11:31 [Server] CServerSideClientBase::Connect( name='SourceTV', userid=0, fake=1, chan->addr= )
01/01 20:11:31 [Server] Disconnect client 'Squad' from server: NETWORK_DISCONNECT_KICKED
"""
# a test server of this engine, 2027-01-01: a network client connects and is dropped again
ACCEPT = "01/01 20:20:50 [NetSteamConn] Accepting Steam Net connection #3551073767 UDP 127.0.0.1:35890\n"
CONNECT = ("01/01 20:20:50 [Server] CServerSideClientBase::Connect( name='unnamed', userid=3, fake=0, "
           "connectiontypeflags=2, chan->addr=127.0.0.1:35890 )\n")
DROP = "01/01 20:20:50 [Server] Disconnect client 'unnamed' from server: NETWORK_DISCONNECT_UNUSUAL (Not a SourceTV proxy)\n"
# libengine2.so's format string "NETWORK_DISCONNECT_REJECT_BANNED to %s: %s is banned"
REFUSAL = "01/01 20:20:50 [Server] NETWORK_DISCONNECT_REJECT_BANNED to 127.0.0.1:35890: kuhy is banned"


@pytest.fixture(autouse=True)
def secret(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(peekserver, "SECRET", tmp_path / "secret")


def _session(tmp_path: Path, posts: list[dict], console: str | None) -> Path:
    active = tmp_path / "active.json"
    active.with_name("active_samples.jsonl").write_text("".join(json.dumps(p) + "\n" for p in posts))
    if console is not None:
        log = peekserver.console_log()
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(console)
    return active


def test_bots_and_gotv_are_nobody() -> None:
    assert startsaw.server(QUIET) == {"server_saw": "nothing"}


def test_an_attempt_and_why_it_ended() -> None:
    got = startsaw.server(QUIET + ACCEPT)
    assert got == {"server_saw": "connecting", "server_line": ACCEPT.strip()}
    assert startsaw.server(ACCEPT + CONNECT)["server_line"] == CONNECT.strip()
    got = startsaw.server(ACCEPT + CONNECT + DROP)
    assert got["server_saw"] == "connecting" and got["server_line"] == DROP.strip()


def test_a_refusal_wins_and_the_password_is_masked(tmp_path: Path) -> None:
    (tmp_path / "secret").write_text("hunter2\n")
    got = startsaw.server(ACCEPT + REFUSAL + " hunter2 " + "x" * 300)
    assert got["server_saw"] == "refused" and "REJECT_BANNED" in got["server_line"]
    assert "hunter2" not in got["server_line"] and len(got["server_line"]) == startsaw.LINE_MAX
    cmd = "[CommandLine] +sv_password hunter2 Rejecting connection"
    assert startsaw.server(cmd) == {"server_saw": "nothing"}


def test_facts(tmp_path: Path) -> None:
    posts = [{"t": T0 + 1, "map": "de_mirage"}, {"t": T0 + 44.04, "map": None}, {"t": T0 + 54, "map": None}]
    menu = {"menu_t": round(T0 + 44.04, 1)}
    active = _session(tmp_path, posts, None)
    assert startsaw.facts("no_join", active) == menu  # no console log: not "nothing"
    _session(tmp_path, posts, "\n")
    assert startsaw.facts("no_join", active) == menu  # an empty one neither
    _session(tmp_path, posts, QUIET)
    assert startsaw.facts("no_join", active) == menu | {"server_saw": "nothing"}
    assert startsaw.facts("logged", active) == menu  # the console is read for a no_join only
    _session(tmp_path, [{"t": T0, "map": "de_dust2"}], None)
    assert startsaw.facts("logged", active) == {}  # never in the menu


def test_the_history_line_and_the_fixed_one(tmp_path: Path) -> None:
    active = _session(tmp_path, [{"t": T0 + 54, "map": None}], QUIET)
    active.write_text(json.dumps({"drill": "trade", "server": "1-de_dust2", "date": "2027-01-01", "started": T0,
                                  "map": "de_dust2", "minutes": 13}))
    ev = {"elapsed_s": 60, "seen_map": False, "server_ready": True, "joined": False, "rejoins": 0}
    row = history.record(active, "dropped", lambda _: dict(ev))
    assert row["why"] == "no_join"
    assert (row["evidence"]["menu_t"], row["evidence"]["server_saw"]) == (round(T0 + 54, 1), "nothing")
    line = reviewgate.fixed(row | {"ended": T0 + 60}, 60)["review"]["summary"]
    assert line == "Never joined: 60 s, server ready, 0 restarts, in the menu at 54 s, the server saw nothing."


def test_words_of_an_old_session_are_none() -> None:
    assert startsaw.words({"started": T0, "evidence": None}) == startsaw.words({}) == ""
    assert startsaw.words({"evidence": {"server_saw": "refused"}}) == ", the server refused you"

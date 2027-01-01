"""Abort ends what the coach started for the drill (kuhy, 2026-12-30: "the cs2 coach STUBBORNLY KEEPS ON TRYING to
launch cs2 and the server even though I clicked ABORT already on it")."""
from __future__ import annotations

import json
import time
from pathlib import Path
from unittest import mock

import pytest

from coach import aborting, cs2ctl, gui_data, launch, peekserver, rejoin, serverdrills
from coach import practice as P
from coach.launch import PracticeError

CLOSE = aborting.close  # before conftest stubs it


@pytest.fixture
def coach(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """A server drill's start with no CS2, server or video of his; `did`: what the coach did."""
    did: dict = {"launch": [], "stopped": 0, "joins": 0, "closed": 0, "boot": lambda: "sid"}
    t = {"id": None, "map": "de_dust2", "mode": "casual", "modes": None, "exec": None, "cmd": None}
    monkeypatch.setattr(P, "DATA", tmp_path)
    monkeypatch.setattr(P, "ACTIVE", tmp_path / "active.json")
    monkeypatch.setattr(P, "SAMPLES", tmp_path / "samples.jsonl")
    monkeypatch.setattr(P, "_target", lambda d, server=True, avoid=(): t | {"server": "flashes" if server else None})
    monkeypatch.setattr(P, "_launch", lambda x: did["launch"].append(x["server"]) or "launched")
    monkeypatch.setattr(P.leadin, "pick", lambda drill, i, day, part: (drill(i), 10, day, None))
    monkeypatch.setattr(P.refill, "more", lambda *a: False)
    monkeypatch.setattr(P.recording, "start", lambda a: None)
    monkeypatch.setattr(P.recording, "stop", lambda: None)
    monkeypatch.setattr(P, "_credit", lambda a, ev: None)
    monkeypatch.setattr(P, "evidence", lambda a, now=None: {"seen_map": False})
    monkeypatch.setattr(cs2ctl, "set_session_cfg", lambda name: None)
    monkeypatch.setattr(peekserver, "boot", lambda *a, **o: did["boot"]())
    monkeypatch.setattr(peekserver, "stop", lambda: did.update(stopped=did["stopped"] + 1))
    monkeypatch.setattr(rejoin, "stop_joins", lambda: did.update(joins=did["joins"] + 1))
    monkeypatch.setattr(aborting, "close", lambda started: did.update(closed=did["closed"] + 1))
    return did


def test_abort_ends_the_join_links_the_server_and_the_cs2_it_opened(coach: dict) -> None:
    P.start("flashes")
    gui_data.apply("abort", {})  # his click
    assert P._load_active() is None
    assert (coach["joins"], coach["stopped"], coach["closed"]) == (1, 1, 1)


def test_the_locks_own_abort_leaves_cs2(coach: dict) -> None:
    P.start("flashes")
    P.abort()
    assert (coach["joins"], coach["closed"]) == (1, 0)


def test_a_cs2_he_had_open_or_is_on_a_map_in_stays(coach: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    P.start("flashes")
    P.SAMPLES.write_text(json.dumps({"t": time.time(), "map": "de_dust2"}) + "\n")
    P.abort(his=True)
    monkeypatch.setattr(P, "_launch", lambda t: "steam")  # it ran already
    P.start("flashes")
    P.abort(his=True)
    P.abort(his=True)  # nothing runs
    assert coach["closed"] == 0


def test_an_abort_while_the_server_boots_starts_no_cs2(coach: dict) -> None:
    """The server the abort stopped read as "would not come up", so CS2 got the console version."""
    coach["boot"] = lambda: P.abort(his=True)  # his click meanwhile; boot: None, no server
    with pytest.raises(PracticeError) as e:
        P.start("flashes")
    assert e.value.code == "aborted" and coach["launch"] == [] and P._load_active() is None
    coach["boot"] = lambda: None  # the next start: no abort since, so the console version as ever
    P.start("flashes")
    assert coach["launch"] == [None]


def test_no_more_links_once_he_closed_cs2(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[str] = []
    monkeypatch.setattr(serverdrills, "ready_session", lambda drill: "sid")
    monkeypatch.setattr(serverdrills, "joined", lambda drill, sid: False)
    monkeypatch.setattr(launch, "_steam_url", sent.append)
    monkeypatch.setattr(launch, "JOIN_WAIT_S", 0.0)
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: len(sent) < 2)
    launch._join("steam://connect/x", "flashes")
    assert len(sent) == 2  # not the full count: each one more would open CS2 again
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: False)  # closed while it was loading: not even one
    launch._join("steam://connect/x", "flashes")
    assert len(sent) == 2


def test_it_waits_for_the_cs2_steam_is_still_opening(monkeypatch: pytest.MonkeyPatch) -> None:
    up = iter([False, False, True])
    monkeypatch.setattr(aborting.time, "sleep", lambda s: None)
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: next(up))
    with mock.patch.object(cs2ctl, "quit_cs2", return_value=True) as quit_:
        CLOSE({"started": time.time() - 100, "asked_t": time.time()}).join(5)  # from the last ask
    quit_.assert_called_once_with()


def test_it_closes_no_cs2_of_a_later_start(monkeypatch: pytest.MonkeyPatch) -> None:
    now = time.time()
    monkeypatch.setattr(aborting.time, "sleep", lambda s: None)
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: False)
    with mock.patch.object(cs2ctl, "quit_cs2") as quit_:
        assert not aborting._close(now - aborting.OPENING_S, now)  # Steam never opened it
        aborting.STARTING.write_text("spray")
        assert not aborting._close(now, now - 5)  # he started another drill meanwhile
    quit_.assert_not_called()

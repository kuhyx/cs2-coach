"""coach.startstages: how far a server drill's start got, and who aborted it (review 1798830540)."""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from coach import aborting, cs2ctl, history, launch, menujoin, peekserver, serverdrills, startstages


@pytest.fixture(autouse=True)
def _session(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(serverdrills, "ready_session", lambda drill: "s1")
    monkeypatch.setattr(startstages.time, "sleep", lambda s: None)


def test_watch_notes_the_process_then_the_window(monkeypatch: pytest.MonkeyPatch) -> None:
    wins, running = iter([None, None, "7"]), iter([False, True])
    monkeypatch.setattr(cs2ctl, "cs2_window", lambda visible: next(wins))
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: next(running))
    startstages.watch("trade").join(5)
    got = startstages.stages("s1")
    assert got["cs2_up_t"] <= got["window_t"] and got["links_sent"] == 0


def test_a_cs2_that_never_starts_reads_null(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(startstages, "WATCH_S", 0.0)
    startstages.watch("trade").join(5)
    assert startstages.stages("s1") == {"cs2_up_t": None, "window_t": None, "links_sent": 0, "last_link_t": None}
    assert startstages.stages("other") == {} and startstages.stages(None) == {}


def test_links_count_over_a_restart_and_a_new_session_starts_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    startstages.link("trade")
    startstages.link("trade")
    assert startstages.stages("s1")["links_sent"] == 2 and startstages.stages("s1")["last_link_t"]
    startstages._first("s1", "window_t")
    first = startstages.stages("s1")["window_t"]
    startstages._first("s1", "window_t")
    assert startstages.stages("s1")["window_t"] == first
    monkeypatch.setattr(serverdrills, "ready_session", lambda drill: "s2")
    startstages.link("trade")
    assert startstages.stages("s2")["links_sent"] == 1 and startstages.stages("s2")["window_t"] is None


def test_no_server_session_notes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    startstages.link(None)
    monkeypatch.setattr(serverdrills, "ready_session", lambda drill: None)
    startstages.link("trade")
    assert startstages.watch("trade") is None and not startstages.FILE.exists()


def test_a_bad_or_unwritable_file_never_fails_a_start(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    startstages.FILE.write_text("[]")
    assert startstages.stages("s1") == {}
    (blocked := tmp_path / "file").write_text("")
    monkeypatch.setattr(startstages, "FILE", blocked / "start_stages.json")
    startstages.link("trade")
    assert startstages.stages("s1") == {}


def test_launching_into_the_server_counts_every_link(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: True)
    monkeypatch.setattr(launch, "_steam_url", lambda url: None)
    monkeypatch.setattr(launch, "_join_later", lambda url, drill: None)
    monkeypatch.setattr(peekserver, "connect_url", lambda: "steam://connect/x")
    assert launch.launch_server({"server": "trade"}) == "steam"
    monkeypatch.setattr(serverdrills, "joined", lambda drill, sid: False)
    monkeypatch.setattr(launch, "JOIN_WAIT_S", -1)
    launch._join("steam://connect/x", "trade")
    assert startstages.stages("s1")["links_sent"] == 1 + menujoin.LINKS


def test_the_join_process_watches_beside_the_join(monkeypatch: pytest.MonkeyPatch) -> None:
    did: list = []
    monkeypatch.setattr(startstages, "watch", did.append)
    monkeypatch.setattr(launch, "_connect_when_up", lambda url, drill: did.append(url))
    monkeypatch.setattr(peekserver, "connect_url", lambda: "steam://connect/x")
    launch.main(["--join", "trade"])
    assert did == ["trade", "steam://connect/x"]


@pytest.mark.parametrize(("his", "who"), [(True, "him"), (False, "lock")])
def test_an_abort_says_whose_it_was(his: bool, who: str) -> None:
    aborting.note(his)
    assert aborting.ended_by(time.time() - 5) == who
    assert aborting.ended_by(time.time() + 5) is None  # an abort of an earlier session
    with pytest.raises(aborting.PracticeError):
        aborting.check(0.0)


def test_a_stamp_from_before_or_none_names_nobody() -> None:
    assert aborting.ended_by(0.0) is None
    aborting.STAMP.write_text(repr(time.time()))  # as the old code left it
    assert aborting.ended_by(0.0) is None


def record(tmp_path: Path, a: dict, ev: dict) -> dict:
    (active := tmp_path / "active.json").write_text(json.dumps(a | {"stage": "score", "evidence": ev}))
    history.record(active, "dropped", lambda _: ev)
    return history.load()[-1]["evidence"]


def test_history_keeps_a_server_drills_start(tmp_path: Path) -> None:
    startstages.link("trade")
    aborting.note(True)
    a = {"drill": "trade", "server": "s1", "how": "launched", "started": time.time() - 60}
    got = record(tmp_path, a, {"server_ready": True, "seen_map": False})
    assert (got["how"], got["ended_by"], got["links_sent"], got["cs2_up_t"]) == ("launched", "him", 1, None)


def test_a_session_moved_offline_keeps_how_it_started(tmp_path: Path) -> None:
    startstages.link("trade")
    a = {"drill": "trade", "server": None, "how": "failed", "start_sid": "s1", "start_how": "steam",
         "started": time.time() + 5}
    got = record(tmp_path, a, {"server_ready": True, "seen_map": True})
    assert (got["how"], got["ended_by"], got["links_sent"]) == ("steam", None, 1)


def test_a_session_off_the_server_keeps_none_of_it(tmp_path: Path) -> None:
    got = record(tmp_path, {"drill": "spray", "how": "netcon", "started": time.time()}, {"seen_map": True})
    assert not set(startstages.KEYS) & set(got)

"""coach/dmrequeue.py: a DM queue that died with the desktop is started again, only from CS2's menu."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from coach import cs2ctl, dmconsole, dmhint, dmqueue, dmrequeue, dmstripstart, history

RUN, START = dmqueue.run, dmqueue.start  # the real ones (conftest stubs run)
MENU = {"map": None, "mode": None}
DM = {"map": "de_dust2", "mode": "deathmatch"}


class Gone(Exception):
    """Stands for Xlib.error.ConnectionClosedError: run() goes by the name."""


Gone.__name__ = "ConnectionClosedError"


def queue_left(started: float, state: str = "trying", ago: float = 60.0, **kw) -> None:
    """STATE as a queue that died `ago` s ago left it (its pid no longer a process)."""
    s = {"state": state, "started": started, "t": time.time() - ago, "pid": 2**22 + 1, "born": 1}
    dmqueue.STATE.write_text(json.dumps(s | kw))


def gsi(smp: dict, ago: float = 1.0) -> None:
    dmqueue.LAST.write_text(json.dumps(smp | {"t": time.time() - ago}))


@pytest.fixture
def game(monkeypatch: pytest.MonkeyPatch):
    """The dead queue of a session started 100 s ago, CS2 running in its menu; restarts noted."""
    started = time.time() - 100
    g = SimpleNamespace(a={"drill": "dm", "started": started}, samples=[], queued=[])
    g.practice = SimpleNamespace(_load_active=lambda: g.a, _samples=lambda: g.samples, MAX_SESSION=3 * 3600)
    queue_left(started)
    gsi(MENU)
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: True)
    monkeypatch.setattr(dmqueue, "start", lambda s, disconnect, again=False: g.queued.append((s, disconnect, again)))
    return g


def said() -> str:
    return dmconsole.LOG.read_text() if dmconsole.LOG.exists() else ""


def test_restarts_in_the_menu_within_its_bounds(game) -> None:
    now = time.time()
    dmrequeue.look(game.practice, now)
    assert game.queued == [(game.a["started"], False, True)] and "started again (1 of 5)" in said()
    dmrequeue.look(game.practice, now + dmrequeue.GAP_S - 1)
    assert len(game.queued) == 1 and dmrequeue.since(game.a["started"]) == now
    for i in range(1, 8):
        dmrequeue.look(game.practice, now + i * dmrequeue.GAP_S)
    assert len(game.queued) == dmrequeue.MAX_RESTARTS and "no more" in said()
    assert dmrequeue.restarts(1.0) == [] and dmrequeue.since(1.0) == 1.0  # another session's


@pytest.mark.parametrize("why", ["none", "not dm", "scored", "stale session", "alive", "long dead", "was on a dm map",
                                 "on a map", "silent", "no post", "in a dm", "session sample", "no cs2"])
def test_no_restart(game, monkeypatch, why) -> None:
    started = game.a["started"]
    if why == "none":
        game.a = None
    elif why == "not dm":
        game.a["drill"] = "match"
    elif why == "scored":
        game.a["stage"] = "score"
    elif why == "stale session":
        game.practice.MAX_SESSION = 10
    elif why == "alive":
        queue_left(started, pid=os.getpid(), born=dmqueue.born(os.getpid()))
    elif why == "long dead":
        queue_left(started, ago=dmrequeue.DIED_S + 1)
    elif why == "was on a dm map":
        game.samples = [DM | {"t": started + 5}, MENU | {"t": started + 50}]
    elif why == "on a map":
        gsi({"map": "de_nuke", "mode": "competitive"})
    elif why == "silent":
        gsi(MENU, ago=dmqueue.GSI_FRESH + 5)
    elif why == "no post":
        dmqueue.LAST.unlink()
    elif why == "in a dm":
        monkeypatch.setattr(dmqueue, "in_dm", lambda: True)
    elif why == "session sample":
        dmqueue.SAMPLES.write_text(json.dumps({"map": "de_nuke", "t": time.time()}))
    else:
        monkeypatch.setattr(cs2ctl, "cs2_running", lambda: False)
    dmrequeue.look(game.practice, time.time())
    assert game.queued == [] and not dmrequeue.STATE.exists()


def test_dead_only_when_the_trying_process_is_gone(monkeypatch) -> None:
    queue_left(100.0)
    assert dmrequeue.dead(100.0)
    for kw in ({"state": "queued"}, {"state": "error"}, {"ago": 1.0}, {"born": None}, {"pid": "x"}):
        queue_left(100.0, **kw)
        assert not dmrequeue.dead(100.0), kw
    queue_left(100.0, pid=os.getpid())  # his pid taken by a later process
    assert dmrequeue.dead(100.0)
    dmqueue.STATE.write_text(json.dumps({"state": "trying", "started": 100.0, "t": 1.0}))  # an old coach's
    assert not dmrequeue.dead(100.0)
    dmqueue.STATE.write_text("[]")
    assert dmqueue.saved() == {}
    queue_left(100.0)
    monkeypatch.setattr(dmqueue.Path, "read_text", lambda self: (_ for _ in ()).throw(PermissionError()) if self.parts[1] == "proc"
                        else self.open().read())
    assert not dmrequeue.dead(100.0)  # cannot look: left alone


def test_born_is_none_for_an_ended_process() -> None:
    p = subprocess.Popen([sys.executable, "-c", ""])
    os.waitid(os.P_PID, p.pid, os.WEXITED | os.WNOWAIT)  # ended, not reaped
    assert dmqueue.born(p.pid) is None
    p.wait()
    assert dmqueue.born(p.pid) is None and dmqueue.born(os.getpid()) > 0


def test_the_queue_renews_only_its_own_state(monkeypatch) -> None:
    clock = [0.0]
    check = dmqueue.guard(100.0, 100.0, now=lambda: clock[0])
    dmqueue._save("trying", 100.0)
    wrote = dmqueue.saved()["t"]
    monkeypatch.setattr(dmqueue.time, "time", lambda: wrote + 50)
    assert not check() and dmqueue.saved()["t"] == wrote  # not BEAT_S yet
    clock[0] = dmqueue.BEAT_S
    assert not check() and dmqueue.saved()["t"] == wrote + 50
    queue_left(200.0)  # a newer queue's
    clock[0] += dmqueue.BEAT_S
    dmqueue.SAMPLES.write_text(json.dumps({"map": "de_nuke", "t": wrote + 50}))
    assert check() and dmqueue.saved()["started"] == 200.0
    dmqueue._save("trying", 100.0)
    monkeypatch.setattr(dmqueue, "_save", lambda *a: (_ for _ in ()).throw(OSError()))
    clock[0] += dmqueue.BEAT_S
    assert check()  # a missed beat is no end


def fake_x(monkeypatch, drive) -> list:
    switched: list[str] = []
    monkeypatch.setenv("DISPLAY", ":nowhere")
    monkeypatch.setattr(cs2ctl, "switch_map", switched.append)
    monkeypatch.setattr(dmqueue, "_x", lambda: (None, None, None))
    monkeypatch.setattr(dmqueue, "drive", drive)
    return switched


def test_a_restarted_queue_stops_at_any_map_of_the_session(monkeypatch) -> None:
    monkeypatch.setattr(dmstripstart, "display", lambda: {"DISPLAY": ":again"})
    seen: list[bool] = []
    switched = fake_x(monkeypatch, lambda *a, in_map: seen.append(in_map()) or "queued")
    dmqueue.SAMPLES.write_text(json.dumps({"map": "de_nuke", "t": time.time() - 5}))
    started = time.time() - 30
    assert RUN(started, False, True) == "queued" and os.environ["DISPLAY"] == ":again"
    assert RUN(started, True) == "queued"  # the first queue: a map from before it does not count
    assert seen == [True, False] and switched == ["disconnect"]
    assert dmqueue.state(started) == "queued" and dmqueue.saved()["pid"] == os.getpid()


def test_a_dropped_x_server_leaves_the_queue_trying(monkeypatch) -> None:
    for exc, want in ((Gone, "trying"), (RuntimeError, "error")):
        fake_x(monkeypatch, lambda *a, in_map, e=exc: (_ for _ in ()).throw(e()))
        assert RUN(100.0, False) == "error" and dmqueue.state(100.0) == want


def test_again_goes_through_start_and_main(monkeypatch) -> None:
    spawned: list[list[str]] = []
    ran: list[tuple] = []
    monkeypatch.setattr(dmqueue, "_spawn", spawned.append)
    monkeypatch.setattr(dmqueue.shutil, "which", lambda name: "/usr/bin/" + name)
    START(2.0, False, again=True)
    assert spawned[0][-2:] == ["2.0", "--again"]
    monkeypatch.setattr(dmqueue, "run", lambda *a: ran.append(a) or "queued")
    dmqueue.main(["2.0", "--again"])
    monkeypatch.setattr(dmqueue.shutil, "which", lambda name: None)
    START(3.0, False, again=True).join(2)
    assert ran == [(2.0, False, True), (3.0, False, True)]


def test_hint_says_queue_now_until_it_runs_again(game) -> None:
    started, ev = game.a["started"], {"seen_map": False}
    assert dmhint.hint(game.a, ev) == dmhint.QUEUE
    late = started + dmhint.NO_QUEUE_S + 5
    dmrequeue.look(game.practice, late - 10)
    dmqueue._save("trying", started)
    assert dmhint.hint(game.a, ev, now=late) == dmhint.QUEUEING  # counted from the restart
    assert dmhint.hint(game.a, ev, now=late + dmhint.NO_QUEUE_S) == dmhint.NO_QUEUE


def test_evidence_counts_restarts_and_the_time_to_the_map(game, tmp_path) -> None:
    started = game.a["started"]
    active = tmp_path / "active.json"
    active.write_text(json.dumps(game.a | {"date": "2026-12-30"}))
    dmrequeue.look(game.practice, time.time())
    (tmp_path / "active_samples.jsonl").write_text("".join(
        json.dumps(s) + "\n" for s in (MENU | {"t": started + 1}, DM | {"t": started + 401})))
    row = history.record(active, "partial", lambda a: {"seen_map": True})
    assert row["evidence"]["queue_restarts"] == 1 and row["evidence"]["first_map_s"] == 401
    assert dmrequeue.facts(started, Path(tmp_path / "none")) == {"queue_restarts": 1}


def test_the_watch_survives_an_error(monkeypatch, capsys) -> None:
    naps = iter([None, None])
    monkeypatch.setattr(dmrequeue.time, "sleep", lambda s: next(naps))
    monkeypatch.setattr(dmrequeue, "look", lambda p, now: 1 / 0)
    with pytest.raises(StopIteration):
        dmrequeue.run(None)
    assert capsys.readouterr().err.count("ZeroDivisionError") == 2

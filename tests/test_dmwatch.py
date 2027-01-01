"""coach/dmwatch.py: a strip gone during a DM is started again, and what the strip says when it ends."""
from __future__ import annotations

import fcntl
import importlib.util
import json
import signal
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from coach import cs2ctl, dmboard, dmconsole, dmstripstart, dmwatch, history

SPEC = importlib.util.spec_from_file_location("dmstrip_w", Path(__file__).resolve().parent.parent / "tools" / "dmstrip.py")
dmstrip = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dmstrip)
T = 1000.0


def coach(a: dict | None, samples: list | None = None) -> SimpleNamespace:
    return SimpleNamespace(_load_active=lambda: a, _samples=lambda: [{"t": T}] if samples is None else samples,
                           _on_target=lambda _a, s: not s.get("off"), MAX_SESSION=3600, GSI_ALIVE=25.0)


DM = {"drill": "dm", "started": T - 100}


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> list:
    """CS2 runs at time T, no strip holds the lock; returns the launches."""
    launched: list = []
    monkeypatch.setattr(dmstripstart, "launch", lambda: launched.append(1))
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: True)
    monkeypatch.setattr(dmwatch.time, "time", lambda: T)
    return launched


def test_the_lock_is_seen_without_taking_it(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    assert not dmwatch.held()  # no file: no strip
    with dmwatch.LOCK.open("a") as f:
        assert not dmwatch.held()
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert dmwatch.held()
    assert not dmwatch.held()
    monkeypatch.setattr(dmwatch, "LOCKS", tmp_path / "no-locks")
    assert dmwatch.held()  # can't tell: no restart


@pytest.mark.parametrize(("a", "samples"), [
    (None, None), ({"drill": "flow", "started": T}, None), (DM | {"stage": "score"}, None),
    (DM | {"started": T - 4000}, None), (DM, []), (DM, [{"t": T - 26}]), (DM, [{"t": T, "off": 1}])])
def test_no_strip_wanted(world: list, a: dict | None, samples: list | None) -> None:
    assert dmwatch.wanted(coach(a, samples)) is None
    free = [0.0]
    dmwatch.look(coach(a, samples), free, T)
    assert free == [] and world == []


def test_not_once_cs2_is_closed(world: list, monkeypatch: pytest.MonkeyPatch) -> None:
    assert dmwatch.wanted(coach(DM)) == DM
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: False)
    assert dmwatch.wanted(coach(DM)) is None


def test_restarted_after_five_seconds_free(world: list, monkeypatch: pytest.MonkeyPatch) -> None:
    free: list = []
    dmwatch.look(coach(DM), free, T)
    dmwatch.look(coach(DM), free, T + 4)
    assert world == []
    dmwatch.look(coach(DM), free, T + 5)
    assert world == [1] and free == []
    assert "Strip was gone: started again (1 of 5)" in dmconsole.LOG.read_text()
    assert dmwatch.facts(DM["started"]) == {"strip_shots": 0, "strip_restarts": 1}
    monkeypatch.setattr(dmwatch, "held", lambda: True)  # it lives
    free = [T]
    dmwatch.look(coach(DM), free, T + 60)
    assert world == [1] and free == []


def test_a_strip_that_dies_at_once_is_given_up(world: list) -> None:
    free: list = []
    for s in range(0, 400, 5):
        dmwatch.look(coach(DM), free, T + s)
    times = json.loads(dmwatch.STATE.read_text())["restarts"]
    assert world == [1] * 5 and min(b - a for a, b in zip(times, times[1:])) >= dmwatch.GAP_S
    assert dmconsole.LOG.read_text().count("no more") == 1
    dmwatch.look(coach(DM | {"started": T}), [T], T + 500)  # the next session starts over
    assert world == [1] * 6


def test_counts_are_the_sessions_own_and_never_break(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    dmwatch.shot(None)
    dmwatch.shot(T, 0)
    assert not dmwatch.STATE.exists()
    dmwatch.shot(T)
    dmwatch.shot(T)
    dmwatch.shot(T, -1)
    assert dmwatch.facts(T) == {"strip_shots": 1, "strip_restarts": 0}
    assert dmwatch.facts(T + 1) == {"strip_shots": 0, "strip_restarts": 0}
    dmwatch.STATE.write_text("[")
    assert dmwatch.facts(T)["strip_shots"] == 0
    (tmp_path / "file").write_text("")
    monkeypatch.setattr(dmwatch, "STATE", tmp_path / "file" / "x.json")
    dmwatch.shot(T)  # unwritable: nothing raised


def test_the_evidence_of_a_dm_keeps_them(tmp_path: Path) -> None:
    dmwatch.shot(T)
    active = tmp_path / "active.json"
    active.write_text(json.dumps({"drill": "dm", "started": T}))
    row = history.record(active, "dropped", lambda a: {"rules": {}})
    assert (row["evidence"]["strip_shots"], row["evidence"]["strip_restarts"]) == (1, 0)


def test_run_looks_every_five_seconds_and_survives(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    class Stop(BaseException):
        pass

    naps, looks = iter([None, None]), []

    def sleep(s: float) -> None:
        assert s == 5.0
        if next(naps, 1):
            raise Stop

    def look(*a) -> None:
        looks.append(1)
        raise RuntimeError("boom")

    monkeypatch.setattr(dmwatch.time, "sleep", sleep)
    monkeypatch.setattr(dmwatch, "look", look)
    with pytest.raises(Stop):
        dmwatch.run(None)
    assert looks == [1, 1] and capsys.readouterr().err.count("boom") >= 2


def test_the_strip_names_the_signal_that_ends_it(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    hooks, killed = {}, []
    monkeypatch.setattr(dmwatch.signal, "signal", hooks.__setitem__)
    monkeypatch.setattr(dmwatch.os, "kill", lambda pid, num: killed.append(num))
    dmwatch.on_signals()
    assert set(hooks) == {signal.SIGTERM, signal.SIGHUP, signal.SIGINT}
    hooks[signal.SIGTERM](signal.SIGTERM, None)
    assert "Strip ends: SIGTERM" in capsys.readouterr().out
    assert killed == [signal.SIGTERM] and hooks[signal.SIGTERM] == signal.SIG_DFL


def test_the_strip_says_why_the_coach_did_not_answer(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    monkeypatch.setattr(dmstrip.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 1, stdout="", stderr="Traceback\nKeyError: 'x'\n"))
    assert dmstrip.poll() is None and "did not answer (KeyError: 'x')" in capsys.readouterr().out

    def slow(*a, **k):
        raise subprocess.TimeoutExpired("x", 20)

    monkeypatch.setattr(dmstrip.subprocess, "run", slow)
    assert dmstrip.poll() is None and "(TimeoutExpired)" in capsys.readouterr().out


def test_the_strip_counts_its_shots(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dmstrip.dmlast, "detail", lambda *a: "d")
    monkeypatch.setattr(dmstrip.dmlast, "say", lambda *a: "s")
    live = SimpleNamespace(feed=lambda *a: "0 stopped, 0/1", shots=[1, 2, 3], last={"last": {"class": "still"}}, rule="tap", board=dmboard.Board(), context=lambda *a: None)
    st = {"on": True, "started": T}
    watch = SimpleNamespace(shot=lambda *a: None, post=lambda s, lv: bool(lv.shots.pop()))
    for _ in range(3):
        dmstrip.heard(st, live, watch, (1, "b1", "press"))
    post = Path(dmwatch.STATE).with_name("post.json")
    post.write_text('{"t": 1}')
    dmstrip.late(st, live, watch, post)
    assert dmwatch.facts(T)["strip_shots"] == 2


def test_a_running_strip_holds_its_lock_and_is_the_only_one(world: list, monkeypatch: pytest.MonkeyPatch,
                                                           capsys: pytest.CaptureFixture) -> None:
    """main() itself: its lock stays taken while it runs (it did not: a second strip was drawn). Then the
    API restarts with that strip alive: resume() and the watch add no second one."""
    seen, windows = [], []

    def mainloop() -> None:
        seen.append(dmwatch.held())
        monkeypatch.setattr(dmstripstart, "launch", dmstrip.main)  # a launch is another main()
        dmstripstart.resume({"drill": "dm", "started": T}, 3600)
        free: list = []
        for s in range(0, 60, 5):
            dmwatch.look(coach(DM), free, T + s)

    def window(root, font_pt: int, y_frac: float) -> None:
        windows.append(root)

    root = SimpleNamespace(withdraw=lambda: None, after=lambda *a: None, mainloop=mainloop)
    monkeypatch.setattr(dmstrip.tk, "Tk", lambda: root)
    monkeypatch.setattr(dmstrip.dmwindow, "Strip", window)
    monkeypatch.setattr(dmstrip.threading, "Thread", lambda **k: SimpleNamespace(start=lambda: None))
    monkeypatch.setattr(dmwatch, "on_signals", lambda: None)
    dmstrip.main()
    assert seen == [True] and len(windows) == 1 and not dmwatch.STATE.exists()  # no restart counted
    assert capsys.readouterr().out.count("another strip holds the lock") == 1
    assert not dmwatch.held()  # it ended


@pytest.mark.parametrize(("out", "want"), [
    ("LANG=C\nDISPLAY=:1\nXAUTHORITY=/x\n", {"DISPLAY": ":1", "XAUTHORITY": "/x"}), (OSError("no"), {})])
def test_a_launch_takes_the_sessions_display_of_now(monkeypatch: pytest.MonkeyPatch, out, want: dict) -> None:
    def run(*a, **k):
        if isinstance(out, Exception):
            raise out
        return subprocess.CompletedProcess(a, 0, stdout=out)
    monkeypatch.setattr(dmstripstart.subprocess, "run", run)
    assert dmstripstart.display() == want

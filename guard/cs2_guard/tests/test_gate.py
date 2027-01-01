# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
from __future__ import annotations

from types import SimpleNamespace

import pytest

from cs2_guard import _gate, _strip
from cs2_guard._lock import Outcome
from cs2_guard._play import Back
from cs2_guard.tests.conftest import NOON, World


@pytest.fixture
def seams(monkeypatch: pytest.MonkeyPatch, world: World) -> SimpleNamespace:
    s = SimpleNamespace(locks=[], outcomes=[], plays=[], setups=[], aborts=[], live=None, hold=None)

    def lock(verdict, today, *, production):
        s.locks.append(verdict)
        out = s.outcomes.pop(0)
        if out.kind == "play":
            pass
        return out

    def play(drill, names):
        s.plays.append(drill)
        back, minutes = s.play_results.pop(0)
        world.credit(NOON.date(), minutes)
        return back, "why"

    monkeypatch.setattr(_gate, "_lock", lock)
    monkeypatch.setattr(_strip, "run_play", play)
    monkeypatch.setattr(_strip, "run_setup", s.setups.append)
    monkeypatch.setattr(_gate, "gate_hold", lambda *, wait: s.hold)
    monkeypatch.setattr(_gate, "plan", lambda: {"items": []})
    monkeypatch.setattr(_gate, "running", lambda: s.live)
    monkeypatch.setattr(_gate._coach, "abort", lambda why: s.aborts.append(1))
    s.play_results = []
    return s


def test_nothing_owed_never_locks(seams, world: World) -> None:
    world.credit(NOON.date(), 40)
    assert _gate.run_gate(production=True) == 0
    assert seams.locks == []


def test_lock_play_short_relock_play_done(seams) -> None:
    seams.outcomes = [Outcome("play", "strafe"), Outcome("play", "dm")]
    seams.play_results = [(Back.RELOCK, 10), (Back.DONE, 30)]
    assert _gate.run_gate(production=True) == 0
    assert [v.minutes for v in seams.locks] == [0, 10]
    assert seams.plays == ["strafe", "dm"] and seams.aborts == [1]


def test_setup_then_lock_again(seams, world: World) -> None:
    seams.outcomes = [Outcome("setup", "strafe", "subscribe"), Outcome("play", "match")]
    seams.play_results = [(Back.DONE, 45)]
    assert _gate.run_gate(production=True) == 0
    assert seams.setups == ["subscribe"] and len(seams.locks) == 2


def test_a_running_session_is_watched_not_locked(seams) -> None:
    seams.live = {"drill": "dm"}
    seams.play_results = [(Back.DONE, 40)]
    assert _gate.run_gate(production=True) == 0
    assert seams.locks == [] and seams.plays == ["dm"]


def test_morning_or_night_hold_skips(seams) -> None:
    seams.hold = "night lockdown already locked tonight at 22:30"
    assert _gate.run_gate(production=True) == 0
    assert seams.locks == []


def test_the_demo_close_ends_the_run(seams) -> None:
    seams.outcomes = [Outcome("closed")]
    assert _gate.run_gate(production=False) == 0


def test_a_hold_waits_then_rejudges(seams, world: World, monkeypatch) -> None:
    world.hold = True
    naps: list[float] = []

    def nap(s: float) -> None:
        naps.append(s)
        world.hold = False
        world.credit(NOON.date(), 40)

    monkeypatch.setattr(_gate._standdown, "wait_s", lambda: 1.0)
    assert _gate.run_gate(production=True, sleep=nap) == 0
    assert naps == [1.0] and seams.locks == []

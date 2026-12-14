# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from cs2_guard import _coach, _lock
from cs2_guard._verdict import decide
from cs2_guard.tests.conftest import NOON, World

PLAN = {"week": {"name": "Drill week"}, "items": [{"drill": "strafe", "name": "Strafe", "minutes": 10}]}


class FakeVar:
    def __init__(self) -> None:
        self.value: Any = None

    def set(self, value: Any) -> None:
        self.value = value


class FakeRoot:
    def __init__(self) -> None:
        self.scheduled: list[Any] = []

    def title(self, _text: str) -> None:
        pass

    def after(self, ms: int, cb: Any) -> None:
        self.scheduled.append((ms, cb))


class FakeWindow:
    def __init__(self, _root: object, config: Any, *, hooks: Any, arbiter: Any) -> None:
        self.config, self.hooks, self.arbiter = config, hooks, arbiter
        self.events: list[str] = []

    def setup(self) -> None:
        self.events.append("setup")

    def grab_input(self) -> None:
        self.events.append("grab")

    def run(self) -> None:
        self.events.append("run")

    def close(self) -> None:
        self.events.append("close")
        self.hooks.on_close()


class FakeArbiter:
    def __init__(self, name: str, rank: int, **_k: Any) -> None:
        self.name, self.rank = name, rank

    def publish(self) -> None:
        pass

    def acquire_holder(self) -> None:
        pass


@pytest.fixture
def lock(monkeypatch: pytest.MonkeyPatch) -> _lock.Cs2Lock:
    monkeypatch.setattr(_lock, "assert_not_under_pytest", lambda _w: None)
    monkeypatch.setattr(_lock, "GateRoot", FakeRoot)
    monkeypatch.setattr(_lock, "Arbiter", FakeArbiter)
    monkeypatch.setattr(_lock, "LockWindow", FakeWindow)
    monkeypatch.setattr(_lock, "wait_for_turn", lambda _a: None)
    monkeypatch.setattr(_lock, "make_vars", lambda _r: SimpleNamespace(
        minutes=FakeVar(), fraction=FakeVar(), status=FakeVar(), error=FakeVar()))
    return _lock.Cs2Lock(decide(NOON), PLAN, production=True)


def test_arms_with_a_global_grab_at_its_rank(lock: _lock.Cs2Lock) -> None:
    window = lock._lock
    assert window.events == ["setup", "grab"]
    assert window.config.rank == 120 and window.config.grab.kind == "global"
    assert lock._vars.minutes.value == "0 / 40 min"


def test_a_started_session_lets_go_to_play(lock: _lock.Cs2Lock) -> None:
    lock.answer("ok", "strafe", "")
    assert lock.outcome == _lock.Outcome("play", "strafe")
    assert "close" in lock._lock.events


def test_a_busy_coach_means_a_session_already_runs(lock: _lock.Cs2Lock) -> None:
    lock.answer("refused", "strafe", "busy")
    assert lock.outcome.kind == "play"


def test_a_workshop_fix_lets_go_briefly(lock: _lock.Cs2Lock) -> None:
    lock.answer("refused", "strafe", "subscribe")
    assert lock.outcome.kind == "setup" and "Subscribe" in lock.outcome.message


def test_other_refusals_stay_locked_with_the_reason(lock: _lock.Cs2Lock) -> None:
    lock.answer("refused", "strafe", "drill")
    lock.answer("error", "strafe", "timed out")
    assert lock.outcome.kind == "released" and "close" not in lock._lock.events
    assert lock._vars.error.value is True and "timed out" in lock._vars.status.value


def test_the_quota_met_releases(lock: _lock.Cs2Lock, world: World) -> None:
    world.credit(NOON.date(), 40)
    lock._refresh()
    assert lock.outcome.kind == "released" and "close" in lock._lock.events


def test_press_runs_the_start_off_the_tk_thread(lock: _lock.Cs2Lock, monkeypatch) -> None:
    started: list[str] = []
    monkeypatch.setattr(_coach, "start", lambda d: started.append(d) or {})
    lock.press("strafe")
    lock.press("strafe")  # a second press while starting is ignored
    reply = lock._answers.get(timeout=2)
    assert reply == ("ok", "strafe", "") and started == ["strafe"]

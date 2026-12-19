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
def arm(monkeypatch: pytest.MonkeyPatch, world: World):
    """Build a Cs2Lock over fakes (no Tk, no grab, no arbiter, the test ledger)."""
    made: list[_lock.Cs2Lock] = []
    monkeypatch.setattr(_lock, "LEDGER", world.ledger)
    monkeypatch.setattr(_lock, "assert_not_under_pytest", lambda _w: None)
    monkeypatch.setattr(_lock, "GateRoot", FakeRoot)
    monkeypatch.setattr(_lock, "Arbiter", FakeArbiter)
    monkeypatch.setattr(_lock, "LockWindow", FakeWindow)
    monkeypatch.setattr(_lock, "wait_for_turn", lambda _a: SimpleNamespace(timed_out=False))
    monkeypatch.setattr(_lock, "stronger_claims", lambda _a: ())
    monkeypatch.setattr(_lock, "make_vars", lambda _r: SimpleNamespace(
        minutes=FakeVar(), fraction=FakeVar(), status=FakeVar(), error=FakeVar()))

    def build(plan: dict[str, object] = PLAN, *, production: bool = True) -> _lock.Cs2Lock:
        made.append(_lock.Cs2Lock(decide(NOON), plan, production=production))
        return made[-1]

    yield build
    for lock in made:
        lock.on_close()


@pytest.fixture
def lock(arm) -> _lock.Cs2Lock:
    return arm()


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


def test_a_higher_lock_armed_later_makes_it_yield(lock: _lock.Cs2Lock, monkeypatch) -> None:
    # kuhy, 2026-12-19: "tutor lock should happen BEFORE cs2"
    monkeypatch.setattr(_lock, "stronger_claims", lambda _a: ("tutor_gate",))
    lock._refresh()
    assert lock.outcome.kind == "yield" and "close" in lock._lock.events


def test_a_lock_armed_by_the_queue_backstop_does_not_yield(arm, monkeypatch) -> None:
    monkeypatch.setattr(_lock, "wait_for_turn", lambda _a: SimpleNamespace(timed_out=True))
    monkeypatch.setattr(_lock, "stronger_claims", lambda _a: ("tutor_gate",))
    lock = arm()
    lock._refresh()
    assert lock.outcome.kind == "released" and "close" not in lock._lock.events


def test_press_runs_the_start_off_the_tk_thread(lock: _lock.Cs2Lock, monkeypatch) -> None:
    started: list[str] = []
    monkeypatch.setattr(_coach, "start", lambda d: started.append(d) or {})
    lock.press("strafe")
    lock.press("strafe")  # a second press while starting is ignored
    reply = lock._answers.get(timeout=2)
    assert reply == ("ok", "strafe", "") and started == ["strafe"]


def test_a_silent_coach_is_said_on_the_lock(arm) -> None:
    lock = arm({"items": [], "error": "coach.today: exit 1"})
    assert lock._vars.error.value is True
    assert "did not answer (coach.today: exit 1)" in lock._vars.status.value
    assert lock._items == [] and lock._week == ""


def test_demo_mode_grabs_locally_with_a_close_button(arm, monkeypatch) -> None:
    lock = arm(production=False)
    assert lock._lock.config.grab.kind == "local"
    built: list[str] = []
    monkeypatch.setattr(_lock, "build_lock",
                        lambda parent, shared, items, press, *, week, games_first:
                        built.append(f"lock {week} {games_first}"))
    monkeypatch.setattr(_lock, "install_credit", lambda parent: built.append("credit"))
    monkeypatch.setattr(_lock, "install_demo_close", lambda parent, cb: built.append("close") or cb())
    lock.build_surface(object(), None)  # type: ignore[arg-type]
    assert built == ["lock Drill week False", "credit", "close"]
    assert lock.outcome.kind == "closed" and "close" in lock._lock.events


def test_production_has_no_close_button(lock: _lock.Cs2Lock, monkeypatch) -> None:
    built: list[str] = []
    monkeypatch.setattr(_lock, "build_lock", lambda *_a, **_k: built.append("lock"))
    monkeypatch.setattr(_lock, "install_credit", lambda parent: built.append("credit"))
    monkeypatch.setattr(_lock, "install_demo_close", lambda *_a: built.append("close"))
    lock.build_surface(object(), None)  # type: ignore[arg-type]
    lock.teardown_surface(None)  # type: ignore[arg-type]
    lock.on_focus_ready(None)
    assert built == ["lock", "credit"]


def test_a_callback_error_is_logged_and_the_lock_stays(lock: _lock.Cs2Lock, caplog) -> None:
    try:
        raise ValueError("bad click")
    except ValueError:
        lock.on_callback_error()
    assert "bad click" in caplog.text and "close" not in lock._lock.events


@pytest.mark.parametrize(("exc", "reply"), [
    (_coach.Refused("subscribe"), ("refused", "strafe", "subscribe")),
    (_coach.CoachError("start: exit 1"), ("error", "strafe", "start: exit 1")),
])
def test_the_start_worker_reports_refusals_and_errors(lock, monkeypatch, exc, reply) -> None:
    def start(_drill: str) -> dict:
        raise exc

    monkeypatch.setattr(_coach, "start", start)
    lock._start("strafe")
    assert lock._answers.get_nowait() == reply


def test_tick_drains_answers_and_rejudges_on_a_ledger_change(lock: _lock.Cs2Lock, world: World) -> None:
    world.credit(NOON.date(), 25)
    assert lock._watcher.changed.wait(timeout=5)  # the real inotify flag on the test ledger
    lock._answers.put(("error", "strafe", "timed out"))
    lock.root.scheduled.clear()
    lock._tick()
    assert "timed out" in lock._vars.status.value
    assert lock._vars.minutes.value == "25 / 40 min"  # still owed: refreshed, not released
    assert lock._polls == 0  # the flag cut the backstop poll short
    assert lock.root.scheduled == [(_lock.TICK_MS, lock._tick)]


def test_tick_polls_the_verdict_as_a_backstop(lock: _lock.Cs2Lock, world: World) -> None:
    lock.root.scheduled.clear()
    lock._tick()
    assert lock._polls == _lock.TICK_MS and lock._vars.minutes.value == "0 / 40 min"
    world.credit(NOON.date(), 40)
    lock._polls = _lock.POLL_INTERVAL_MS - _lock.TICK_MS
    lock.root.scheduled.clear()
    lock._tick()
    assert lock.outcome == _lock.Outcome("released", message="quota met")
    assert lock.root.scheduled == []  # closed: no more ticks


def test_run_hands_over_to_tk_and_says_why(lock: _lock.Cs2Lock) -> None:
    lock.answer("ok", "strafe", "")
    lock._demo_close()  # a second finish does not overwrite the first
    assert lock.run() == _lock.Outcome("play", "strafe")
    assert lock._lock.events == ["setup", "grab", "close", "run"]

# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The gate's helpers: holds, the coach's plan/session, dropping a stalled session."""
from __future__ import annotations

from datetime import datetime

import pytest

from cs2_guard import _coach, _gate
from cs2_guard._lock import Outcome
from cs2_guard._play import Back
from cs2_guard.tests.conftest import NOON, World


def test_gate_hold_morning_first(monkeypatch) -> None:
    seen: dict[str, object] = {}

    def skip(path, *, wait, retry_seconds):
        seen.update(path=path, wait=wait, retry=retry_seconds)
        return "morning session"

    monkeypatch.setattr(_gate, "morning_skip", skip)
    monkeypatch.setattr(_gate, "evening_lockdown_today", lambda _p: pytest.fail("not asked"))
    assert _gate.gate_hold(wait=True) == "morning session"
    assert seen == {"path": _gate.MORNING_SESSION_FILE, "wait": True,
                    "retry": _gate.MORNING_RETRY_SECONDS}


def test_gate_hold_night_lockdown(monkeypatch) -> None:
    monkeypatch.setattr(_gate, "morning_skip", lambda *_a, **_k: None)
    monkeypatch.setattr(_gate, "evening_lockdown_today", lambda _p: datetime(2026, 12, 16, 22, 30))
    assert _gate.gate_hold(wait=False) == "night lockdown already locked tonight at 22:30"


def test_gate_hold_none(monkeypatch) -> None:
    monkeypatch.setattr(_gate, "morning_skip", lambda *_a, **_k: None)
    monkeypatch.setattr(_gate, "evening_lockdown_today", lambda _p: None)
    assert _gate.gate_hold(wait=False) is None


def test_plan_is_the_coachs_list_or_an_error() -> None:
    out = _gate.plan()  # conftest: the coach cannot be asked
    assert out["items"] == [] and "no coach in tests" in str(out["error"])


def test_plan_passes_the_list_through(monkeypatch) -> None:
    monkeypatch.setattr(_coach, "today", lambda: {"items": [{"drill": "dm"}]})
    assert _gate.plan() == {"items": [{"drill": "dm"}]}


def test_names_map_ids_to_names() -> None:
    today = {"items": [{"drill": "dm", "name": "Deathmatch"}, {"drill": "aim"}, "junk"]}
    assert _gate.names(today) == {"match": "Premier match", "dm": "Deathmatch", "aim": "aim"}
    assert _gate.names({"items": "junk"}) == {"match": "Premier match"}


def test_running_is_the_live_session_or_none(monkeypatch) -> None:
    assert _gate.running() is None  # the coach cannot be asked
    monkeypatch.setattr(_coach, "live", lambda: {"drill": "dm"})
    assert _gate.running() == {"drill": "dm"}


@pytest.mark.parametrize("exc", [_coach.CoachError("down"), _coach.Refused("busy")])
def test_a_failed_abort_is_logged_not_raised(monkeypatch, caplog, exc: Exception) -> None:
    def abort() -> None:
        raise exc

    monkeypatch.setattr(_coach, "abort", abort)
    _gate._drop_session("idle")
    assert "could not drop the coach session" in caplog.text


def test_a_relock_drops_the_session_done_does_not(monkeypatch) -> None:
    aborts: list[int] = []
    backs = [(Back.RELOCK, "idle"), (Back.DONE, "session ended")]
    monkeypatch.setattr(_gate._strip, "run_play", lambda drill, names: backs.pop(0))
    monkeypatch.setattr(_coach, "abort", lambda: aborts.append(1))
    _gate._play("dm", {"items": []})
    _gate._play("dm", {"items": []})
    assert aborts == [1]


class FakeLock:
    made: list[tuple[object, object, bool]] = []

    def __init__(self, verdict, today, *, production: bool) -> None:
        FakeLock.made.append((verdict, today, production))

    def run(self) -> Outcome:
        return Outcome("closed")


@pytest.mark.parametrize("production", [True, False])
def test_lock_waits_for_x_only_in_production(monkeypatch, production: bool) -> None:
    waits: list[int] = []
    FakeLock.made = []
    monkeypatch.setattr(_gate, "wait_for_x_server", lambda: waits.append(1))
    monkeypatch.setattr(_gate, "Cs2Lock", FakeLock)
    assert _gate._lock("v", {"items": []}, production=production) == Outcome("closed")
    assert FakeLock.made == [("v", {"items": []}, production)]
    assert waits == ([1] if production else [])


def test_a_hold_with_nothing_owed_ends_the_run(monkeypatch, world: World) -> None:
    world.hold = True
    world.credit(NOON.date(), 40)
    monkeypatch.setattr(_gate, "_lock", lambda *_a, **_k: pytest.fail("must not lock"))
    assert _gate.run_gate(production=True, sleep=lambda _s: pytest.fail("must not wait")) == 0


def test_a_released_lock_rejudges_the_day(monkeypatch, world: World) -> None:
    outcomes = [Outcome("released", message="quota met")]

    def lock(*_a, **_k) -> Outcome:
        world.credit(NOON.date(), 40)
        return outcomes.pop(0)

    monkeypatch.setattr(_gate, "gate_hold", lambda *, wait: None)
    monkeypatch.setattr(_gate, "_lock", lock)
    assert _gate.run_gate(production=True) == 0
    assert outcomes == []

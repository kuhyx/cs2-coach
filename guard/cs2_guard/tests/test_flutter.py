# Copyright (c) 2027 Krzysztof Rudnicki. MIT License.
"""The lock and the strip with a program in the place of the Flutter one."""

from __future__ import annotations

import json
import sys
import time
from typing import Any

from gatelock.corner_strip import StripContent
from gatelock.flutter_window import WindowDiedError
import pytest

from cs2_guard import _coach, _flutter, _focus, _gate, _lock, _strip
from cs2_guard._lock import Outcome
from cs2_guard._play import Back
from cs2_guard._verdict import decide
from cs2_guard.tests.conftest import NOON, World

PLAN: dict[str, object] = {"week": {"name": "Drill week"}, "items": [
    {"drill": "strafe", "name": "Strafe", "minutes": 10},
    {"drill": "spray", "drilled": True},
]}
FAKE = """#!{python}
import json, os, sys, threading, time
here, kind = os.path.dirname(os.path.abspath(__file__)), sys.argv[1]
def talk():
    for wait, event in json.load(open(f"{{here}}/plan.json")):
        time.sleep(wait)
        if event == "die":
            os._exit(3)
        print(json.dumps(event), flush=True)
threading.Thread(target=talk, daemon=True).start()
for line in sys.stdin:
    said = json.loads(line)
    if said.get("close"):
        break
    with open(f"{{here}}/{{kind}}.log", "a") as log:
        log.write(json.dumps(said["state"]) + "\\n")
print(json.dumps({{"event": "closed"}}), flush=True)
"""
UP = [0, {"event": "up"}]


def press(drill: str, wait: float = 0.05) -> list[Any]:
    return [wait, {"event": "press", "id": drill}]


@pytest.fixture
def window(tmp_path, monkeypatch, world: World):
    """Set what the program says; ``window.shown(kind)`` is what it was shown."""
    program = tmp_path / "cs2_guard_gate"
    program.write_text(FAKE.format(python=sys.executable))
    program.chmod(0o755)
    monkeypatch.setattr(_flutter, "PROGRAM", program)
    monkeypatch.setattr(_flutter, "TICK", 0.02)
    monkeypatch.setattr(_flutter, "assert_not_under_pytest", lambda _w: None)
    monkeypatch.setattr(_lock, "LEDGER", world.ledger)

    def say(*events: Any) -> None:
        (tmp_path / "plan.json").write_text(json.dumps(events))

    say.shown = lambda kind: [  # type: ignore[attr-defined]
        json.loads(line) for line in (tmp_path / f"{kind}.log").read_text().splitlines()
    ]
    return say


def lock(plan: dict[str, object] = PLAN, *, production: bool = True) -> _flutter.FlutterLock:
    return _flutter.FlutterLock(decide(NOON), plan, production=production)


def test_a_press_starts_the_drill_and_lets_go(window, monkeypatch) -> None:
    monkeypatch.setattr(_coach, "start", lambda _d: time.sleep(0.2))
    window(UP, press("strafe"))
    assert lock().run() == Outcome("play", "strafe")
    first = window.shown("lock")[0]
    assert first["title"] == "CS2 practice · Drill week"
    assert first["minutes"] == ["0 / 40 min"] and first["fraction"] == 0
    assert first["rows"] == [["strafe", "Strafe", "10 min"], ["match", "Ranked", ""]]
    assert first["main"] == "strafe"
    assert any(s["status"] == "Starting CS2…" for s in window.shown("lock"))


def test_a_refusal_is_said_and_the_met_quota_releases(window, monkeypatch, world) -> None:
    def start(_drill: str) -> None:
        raise _coach.Refused("drill")

    monkeypatch.setattr(_coach, "start", start)
    window(UP, press("strafe"))
    held = lock()
    turns = iter(range(10_000))

    def turn(ms: int) -> None:
        if next(turns) == 15:
            world.credit(NOON.date(), 40)
        _lock.LockRules._turn(held, ms)

    monkeypatch.setattr(held, "_turn", turn)
    assert held.run() == Outcome("released", message="quota met")
    assert any(s["error"] and s["status"] == "Drill" for s in window.shown("lock"))


def test_the_minutes_grow_while_it_holds(window, world) -> None:
    window(UP)
    held = lock()
    world.credit(NOON.date(), 25)
    held._refresh()
    assert held._state["minutes"] == ["25 / 40 min"] and not held._closed
    held._watcher.close()


def test_a_silent_coach_is_said(window) -> None:
    window(UP, [0.1, {"event": "close"}])
    assert lock({"items": [], "error": "exit 1"}, production=False).run() == Outcome("closed")
    shown = window.shown("lock")[0]
    assert shown["error"] and "Coach: exit 1" in shown["status"]
    assert shown["main"] == "match"


def test_a_failed_turn_keeps_the_lock_and_is_logged_once(window, monkeypatch, caplog) -> None:
    window(UP, [0.3, "die"])
    held = lock()
    monkeypatch.setattr(held, "_refresh", lambda: 1 / 0)
    monkeypatch.setattr(_lock, "POLL_INTERVAL_MS", 0)
    with pytest.raises(WindowDiedError):
        held.run()
    assert caplog.text.count("a turn of the lock failed") == 1


@pytest.mark.parametrize("events", [[[0.05, "die"]], [UP, [0, {"event": "closed"}]], []])
def test_tk_takes_over_when_the_window_goes_or_never_comes(
    window, monkeypatch, events
) -> None:
    monkeypatch.setattr(_flutter, "START_SECONDS", 0.2)
    window(*events)

    class Tk:
        def __init__(self, *_a: object, **_k: object) -> None:
            pass

        def run(self) -> str:
            return "Tk"

    monkeypatch.setattr(_gate, "Cs2Lock", Tk)
    monkeypatch.setattr(_gate, "wait_for_x_server", lambda: None)
    assert _gate._lock(decide(NOON), PLAN, production=True) == "Tk"  # type: ignore[comparison-overlap]
    assert _flutter.WINDOWS.broken


def test_the_strip_says_the_session_and_where_cs2_is(window, monkeypatch) -> None:
    window([0, {"event": "shown"}])
    monkeypatch.setattr(_strip, "_TICK_MS", 10)
    monkeypatch.setattr(_strip, "PLAY_POLL_S", 0.05)
    monkeypatch.setattr(_strip, "outranked", lambda: False)
    monkeypatch.setattr(_focus, "cs2_focused", lambda: None)
    monkeypatch.setattr(_focus, "cs2_rect", lambda: (0, 0, 1920, 1080))
    answers = [{"drill": "strafe", "stage": "run", "evidence": {"cs2": True}}] * 3
    monkeypatch.setattr(_coach, "live", lambda: answers.pop() if answers else None)
    assert _strip.run_play("strafe", {"strafe": "Strafe"}) == (Back.DONE, "session ended")
    shown = window.shown("strip")
    assert shown[0] == {"shown": False, "title": "", "lines": [], "cs2": None}
    assert shown[1]["title"] == "CS2 · Strafe" and shown[1]["cs2"] == [0, 0, 1920, 1080]


def test_a_strip_that_dies_goes_on_in_tk(window, monkeypatch) -> None:
    window([0.05, "die"])
    turns: list[str] = []

    def turn(strip: _flutter.Corner) -> bool:
        turns.append(type(strip).__module__)
        strip.show(StripContent("CS2", ()))
        return "cs2_guard._strip" not in turns

    monkeypatch.setattr(_strip, "enumerate_outputs", lambda _root: None)
    monkeypatch.setattr(_strip, "strip_rect", lambda _scan, _cs2: None)
    _strip._hold(turn, 100)
    assert turns[0] == "cs2_guard._flutter" and turns[-1] == "cs2_guard._strip"

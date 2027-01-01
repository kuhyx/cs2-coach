# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The coach CLI wrapper and the xdotool focus probe, with subprocess faked."""
from __future__ import annotations

import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from cs2_guard import _coach, _focus
from cs2_guard._constants import COACH, COACH_PYTHON, COACH_TIMEOUT_S

REAL_CALL = _coach._call  # conftest swaps it for "no coach" in every test


class FakeRun:
    """Stands in for ``subprocess.run``: records the call, answers or raises."""

    def __init__(self, stdout: str = "", returncode: int = 0, stderr: str = "",
                 exc: BaseException | None = None) -> None:
        self.answer = SimpleNamespace(stdout=stdout, returncode=returncode, stderr=stderr)
        self.exc = exc
        self.calls: list[tuple[list[str], dict[str, Any]]] = []

    def __call__(self, cmd: list[str], **kwargs: Any) -> SimpleNamespace:
        self.calls.append((cmd, kwargs))
        if self.exc is not None:
            raise self.exc
        return self.answer


@pytest.fixture
def run(monkeypatch: pytest.MonkeyPatch):
    """Arm the real ``_call`` over a fake subprocess; set ``.answer``/``.exc`` per test."""
    fake = FakeRun()
    monkeypatch.setattr(_coach, "_call", REAL_CALL)
    monkeypatch.setattr(_coach, "subprocess",
                        SimpleNamespace(run=fake, TimeoutExpired=subprocess.TimeoutExpired))
    return fake


def test_call_runs_the_coach_python_in_its_repo(run: FakeRun) -> None:
    run.answer.stdout = 'log line\n{"items": []}\n'
    assert _coach.today() == {"items": []}
    cmd, kwargs = run.calls[0]
    assert cmd == [str(COACH_PYTHON), "-m", "coach.today"]
    assert kwargs == {"cwd": COACH, "capture_output": True, "text": True,
                      "timeout": COACH_TIMEOUT_S, "check": False}


@pytest.mark.parametrize("exc", [OSError("no python"), subprocess.TimeoutExpired("x", 20)])
def test_a_coach_that_cannot_run_is_an_error(run: FakeRun, exc: BaseException) -> None:
    run.exc = exc
    with pytest.raises(_coach.CoachError, match="coach.practice"):
        _coach.live()


def test_garbage_output_is_an_error(run: FakeRun) -> None:
    run.answer.stdout = "Traceback (most recent call last)"
    with pytest.raises(_coach.CoachError, match="bad output"):
        _coach.start("strafe")


def test_a_refusal_carries_the_code_and_detail(run: FakeRun) -> None:
    run.answer.stdout, run.answer.returncode = '{"error": "subscribe", "detail": {"id": 1}}', 3
    with pytest.raises(_coach.Refused) as refused:
        _coach.start("strafe")
    assert (refused.value.code, refused.value.detail) == ("subscribe", {"id": 1})
    assert run.calls[0][0][2:] == ["coach.practice", "--start", "strafe"]


@pytest.mark.parametrize(("stdout", "code"), [("", 3), ("[1]", 3), ('{"a": 1}', 1)])
def test_a_failed_exit_is_an_error(run: FakeRun, stdout: str, code: int) -> None:
    run.answer.stdout, run.answer.returncode, run.answer.stderr = stdout, code, "boom"
    with pytest.raises(_coach.CoachError, match=f"exit {code}"):
        _coach.abort("idle")


def test_today_and_start_want_an_object(run: FakeRun) -> None:
    run.answer.stdout = "[]"
    with pytest.raises(_coach.CoachError, match="not an object"):
        _coach.today()
    with pytest.raises(_coach.CoachError, match="not an object"):
        _coach.start("strafe")
    run.answer.stdout = '{"ok": true}'
    assert _coach.start("strafe") == {"ok": True}


def test_live_is_the_session_or_none(run: FakeRun) -> None:
    run.answer.stdout = '{"drill": "dm"}'
    assert _coach.live() == {"drill": "dm"}
    run.answer.stdout = "null"
    assert _coach.live() is None
    run.answer.stdout = ""
    assert _coach.live() is None


def test_abort_asks_the_coach_to_drop_it(run: FakeRun) -> None:
    _coach.abort("left the map")
    assert run.calls[0][0][2:] == ["coach.practice", "--abort", "--why", "left the map"]


def test_next_drill_is_the_first_not_done_then_the_first_again() -> None:
    a, b = {"drill": "a", "done": True}, {"drill": "b"}
    assert _coach.next_drill({"items": [a, b]}) is b
    assert _coach.next_drill({"items": [a]}) is a
    assert _coach.next_drill({"items": None}) is None
    assert _coach.next_drill({}) is None


# --- _focus -------------------------------------------------------------------


@pytest.fixture
def xdotool(monkeypatch: pytest.MonkeyPatch):
    fake = FakeRun()
    monkeypatch.setattr(_focus, "shutil", SimpleNamespace(which=lambda _n: "/usr/bin/xdotool"))
    monkeypatch.setattr(_focus, "subprocess",
                        SimpleNamespace(run=fake, TimeoutExpired=subprocess.TimeoutExpired))
    return fake


def test_no_xdotool_cannot_tell(monkeypatch) -> None:
    monkeypatch.setattr(_focus, "shutil", SimpleNamespace(which=lambda _n: None))
    assert _focus.cs2_focused() is None


@pytest.mark.parametrize(("out", "focused"), [
    ("cs2\n", True), ("Counter-Strike 2\n", True), ("steam_app_730", True), ("firefox\n", False),
])
def test_the_focused_class_decides(xdotool: FakeRun, out: str, focused: bool) -> None:
    xdotool.answer.stdout = out
    assert _focus.cs2_focused() is focused
    assert xdotool.calls[0][0] == ["/usr/bin/xdotool", "getactivewindow", "getwindowclassname"]


def test_a_failed_xdotool_cannot_tell(xdotool: FakeRun) -> None:
    xdotool.answer.returncode = 1
    assert _focus.cs2_focused() is None


@pytest.mark.parametrize("exc", [OSError("gone"), subprocess.TimeoutExpired("xdotool", 1)])
def test_a_silent_xdotool_cannot_tell(xdotool: FakeRun, exc: BaseException) -> None:
    xdotool.exc = exc
    assert _focus.cs2_focused() is None


def test_no_xdotool_no_rect(monkeypatch) -> None:
    monkeypatch.setattr(_focus, "shutil", SimpleNamespace(which=lambda _n: None))
    assert _focus.cs2_rect() is None


def test_the_cs2_window_rect(xdotool: FakeRun) -> None:
    xdotool.answer.stdout = "WINDOW=4194917\nX=0\nY=-7\nWIDTH=3840\nHEIGHT=2160\nSCREEN=0\n"
    assert _focus.cs2_rect() == (0, -7, 3840, 2160)
    argv = xdotool.calls[0][0]
    assert argv[1:4] == ["search", "--onlyvisible", "--class"]
    assert argv[4] == "^(counter-strike 2|cs2|steam_app_730)$"  # not the coach's "cs2-coach"


@pytest.mark.parametrize("out", ["", "X=0\nY=zero\nWIDTH=1\nHEIGHT=1\n", "X=0\n"])
def test_a_garbled_geometry_is_no_rect(xdotool: FakeRun, out: str) -> None:
    xdotool.answer.stdout = out
    assert _focus.cs2_rect() is None


def test_no_cs2_window_is_no_rect(xdotool: FakeRun) -> None:
    xdotool.answer.returncode = 1
    assert _focus.cs2_rect() is None


@pytest.mark.parametrize("exc", [OSError("gone"), subprocess.TimeoutExpired("xdotool", 1)])
def test_a_silent_xdotool_is_no_rect(xdotool: FakeRun, exc: BaseException) -> None:
    xdotool.exc = exc
    assert _focus.cs2_rect() is None

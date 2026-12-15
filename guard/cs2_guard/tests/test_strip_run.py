# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The play phase's worker, strip and Tk loops (Tk only on the private xvfb display)."""
from __future__ import annotations

import threading
from types import SimpleNamespace
from typing import Any

import pytest

from cs2_guard import _coach, _focus, _strip
from cs2_guard._play import Back, Watch
from cs2_guard._strip import _LOST, _State, _status, _Strip, content
from cs2_guard.tests.conftest import NOON, World


def state(**kw: Any) -> _State:
    return _State(Watch(pressed=0, drill="strafe"), {"strafe": "Strafe"}, **kw)


# --- the worker -----------------------------------------------------------------


def test_the_worker_posts_the_session_and_the_focus(monkeypatch) -> None:
    s = state()

    def live() -> dict:
        s.stop.set()  # one poll, then the phase ends
        return {"drill": "strafe"}

    monkeypatch.setattr(_coach, "live", live)
    monkeypatch.setattr(_focus, "cs2_focused", lambda: True)
    _strip._ask(s)
    assert s.answers.get_nowait() == ({"drill": "strafe"}, True)
    assert s.answers.empty()


def test_a_silent_coach_is_posted_as_lost(monkeypatch) -> None:
    s = state()

    def focus() -> None:
        s.stop.set()

    monkeypatch.setattr(_focus, "cs2_focused", focus)  # the coach: conftest's CoachError
    _strip._ask(s)
    assert s.answers.get_nowait() == (_LOST, None)


# --- the status line ------------------------------------------------------------


def test_status_lines() -> None:
    s = state(live={"stage": "score"})
    assert _status(s).startswith("Verified.")
    s = state(live={"stage": "run", "evidence": {"on_map": True}}, focused=False)
    assert "not in front" in _status(s)
    s = state(live={"stage": "run", "evidence": "junk"})
    assert _status(s).startswith("Loading")
    s.watch.on_map_seen = 3.0
    assert _status(s) == "Back to the drill map, or the lock returns."
    assert content(s, 1, 40).lines[2] == "active 0/0 min"


# --- the strip on demand ----------------------------------------------------------


class FakeStrip:
    def __init__(self, text: Any) -> None:
        self.texts, self.closed, self.destroyed = [text], False, False

    def show(self, text: Any) -> None:
        self.texts.append(text)

    def destroy(self) -> None:
        self.destroyed = True


@pytest.fixture
def builds(monkeypatch) -> SimpleNamespace:
    """Fake gatelock's strip: ``.made`` the strips built, ``.rect`` the corner found."""
    out = SimpleNamespace(made=[], rect=None)

    def build(root, config, text, *, rect):
        assert rect == out.rect
        out.made.append(FakeStrip(text))
        return out.made[-1]

    monkeypatch.setattr(_strip, "enumerate_outputs", lambda root: ["scan", root])
    monkeypatch.setattr(_strip, "corner_rect", lambda scan: out.rect)
    monkeypatch.setattr(_strip, "build_corner_strip", build)
    return out


def test_no_output_no_strip(builds, caplog) -> None:
    strip = _Strip(object())  # type: ignore[arg-type]
    strip.show(None)  # nothing to hide
    strip.show("text")  # type: ignore[arg-type]
    assert builds.made == [] and "no live output" in caplog.text


def test_the_strip_is_built_reused_rebuilt_and_hidden(builds) -> None:
    builds.rect = (0, 0, 10, 10)
    strip = _Strip(object())  # type: ignore[arg-type]
    strip.show("a")  # type: ignore[arg-type]
    strip.show("b")  # type: ignore[arg-type]
    made = builds.made
    assert len(made) == 1 and made[0].texts == ["a", "b"]
    made[0].closed = True  # closed under us: built again
    strip.show("c")  # type: ignore[arg-type]
    assert len(made) == 2
    strip.show(None)
    assert made[1].destroyed and not made[0].destroyed and strip._strip is None


# --- the Tk loops (xvfb) ---------------------------------------------------------


class Recorder:
    shown: list[Any]

    def __init__(self, _root: object) -> None:
        Recorder.shown = []

    def show(self, text: Any) -> None:
        Recorder.shown.append(text)


@pytest.fixture
def fast(monkeypatch):
    """Short ticks, a recorded strip, and the worker joined before the fakes are undone."""
    workers: list[threading.Thread] = []

    def thread(**kw: Any) -> threading.Thread:
        workers.append(threading.Thread(**kw))
        return workers[-1]

    monkeypatch.setattr(_strip, "_Strip", Recorder)
    monkeypatch.setattr(_strip, "_TICK_MS", 10)
    monkeypatch.setattr(_strip, "PLAY_POLL_S", 0.01)
    monkeypatch.setattr(_strip, "threading", SimpleNamespace(Thread=thread))
    monkeypatch.setattr(_focus, "cs2_focused", lambda: None)
    yield
    for worker in workers:
        worker.join(timeout=5)
        assert not worker.is_alive()


def sessions(monkeypatch, answers: list[Any]) -> None:
    def live() -> Any:
        return answers.pop(0) if answers else None

    monkeypatch.setattr(_coach, "live", live)


def test_play_shows_the_strip_until_the_session_ends(fast, monkeypatch) -> None:
    loading = {"drill": "strafe", "stage": "run", "evidence": {"cs2": True}}
    on_map = {"drill": "strafe", "stage": "run", "evidence": {"cs2": True, "on_map": True}}
    sessions(monkeypatch, [loading, on_map])
    back, why = _strip.run_play("strafe", {"strafe": "Strafe"})
    assert (back, why) == (Back.DONE, "session ended")
    texts = [t for t in Recorder.shown if t is not None]
    assert texts and texts[0].title == "CS2 · Strafe"
    assert texts[0].lines[0] == "0/40 min today"
    assert None in Recorder.shown[1:-1]  # hidden while on the map, CS2 not known unfocused
    assert Recorder.shown[-1] is None  # torn down at the end


def test_play_ends_when_the_quota_is_met(fast, monkeypatch, world: World) -> None:
    world.credit(NOON.date(), 40)
    sessions(monkeypatch, [{"drill": "strafe", "stage": "run", "evidence": {}}] * 1000)
    assert _strip.run_play("strafe", {}) == (Back.DONE, "quota met")
    assert Recorder.shown == [None]


def test_setup_counts_down_then_returns(monkeypatch) -> None:
    monkeypatch.setattr(_strip, "_Strip", Recorder)
    clock = iter([1000.0, 1000.0, 1301.0])
    monkeypatch.setattr(_strip, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    _strip.run_setup("Subscribe first.")
    first = Recorder.shown[0]
    assert first.title == "CS2 · fix first"
    assert first.lines == ("Subscribe first.", "The lock returns in 5:00")
    assert Recorder.shown[1:] == [None]

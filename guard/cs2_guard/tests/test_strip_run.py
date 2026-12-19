# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The play phase's worker, strip and Tk loops (Tk only on the private xvfb display)."""
from __future__ import annotations

import threading
from types import SimpleNamespace
from typing import Any

import pytest

from cs2_guard import _coach, _focus, _strip
from cs2_guard._play import Back, Watch
from gatelock import Output, OutputRect, OutputScan

from cs2_guard._strip import _LOST, _State, _status, _Strip, content, strip_rect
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
    monkeypatch.setattr(_focus, "cs2_rect", lambda: (0, 0, 3840, 2160))
    _strip._ask(s)
    assert s.answers.get_nowait() == ({"drill": "strafe"}, True)
    assert s.answers.empty()
    assert s.cs2_rect == (0, 0, 3840, 2160)


def test_a_silent_coach_is_posted_as_lost(monkeypatch) -> None:
    s = state()

    def focus() -> None:
        s.stop.set()

    monkeypatch.setattr(_focus, "cs2_focused", focus)  # the coach: conftest's CoachError
    monkeypatch.setattr(_focus, "cs2_rect", lambda: None)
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
    s = state(live={"stage": "run", "evidence": {}, "hint": "Queue now in CS2: PLAY > Deathmatch"})
    assert _status(s) == "Queue now in CS2: PLAY > Deathmatch"  # not "Loading…": DM waits for his queue
    s = state(live={"stage": "run", "evidence": "junk"})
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
    out = SimpleNamespace(made=[], rect=None, avoided=[])

    def build(root, config, text, *, rect):
        assert rect == out.rect
        out.made.append(FakeStrip(text))
        return out.made[-1]

    monkeypatch.setattr(_strip, "enumerate_outputs", lambda root: ["scan", root])
    def place(scan, cs2):
        out.avoided.append(cs2)
        return out.rect

    monkeypatch.setattr(_strip, "strip_rect", place)
    monkeypatch.setattr(_strip, "build_corner_strip", build)
    return out


def test_no_output_no_strip(builds, caplog) -> None:
    caplog.set_level("INFO")
    strip = _Strip(object())  # type: ignore[arg-type]
    strip.show(None)  # nothing to hide
    strip.show("text")  # type: ignore[arg-type]
    assert builds.made == [] and "no output free of CS2" in caplog.text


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
    assert made[1].destroyed and strip._strip is None


def test_the_strip_moves_off_cs2_and_waits_when_it_covers_everything(builds) -> None:
    builds.rect = (0, 0, 10, 10)
    strip = _Strip(object())  # type: ignore[arg-type]
    strip.show("a", (5, 5, 1, 1))  # type: ignore[arg-type]
    builds.rect = (10, 0, 10, 10)  # CS2 came up on the strip's output
    strip.show("b", (0, 0, 10, 10))  # type: ignore[arg-type]
    made = builds.made
    assert len(made) == 2 and made[0].destroyed and made[1].texts == ["b"]
    assert builds.avoided == [(5, 5, 1, 1), (0, 0, 10, 10)]
    builds.rect = None  # CS2 on every output: the game stays on top
    strip.show("c", (0, 0, 20, 10))  # type: ignore[arg-type]
    assert made[1].destroyed and strip._strip is None and len(made) == 2


# --- where the strip goes ----------------------------------------------------------

UHD = Output("DP-1", connected=True, rect=OutputRect(0, 0, 3840, 2160), primary=True)
QHD = Output("HDMI-1", connected=True, rect=OutputRect(3840, 0, 2560, 1440))
DARK = Output("DP-2", connected=False, rect=None)


def scan(*outputs: Output) -> OutputScan:
    return OutputScan(outputs, source="xrandr", ok=True)  # type: ignore[arg-type]


@pytest.mark.parametrize(("outputs", "cs2", "where"), [
    ((UHD, QHD), None, QHD.rect),  # CS2 not up yet: it opens on the primary
    ((UHD, QHD), (0, -7, 3840, 2160), QHD.rect),  # CS2 on the 4K
    ((UHD, QHD, DARK), (3840, 0, 2560, 1440), UHD.rect),  # CS2 moved to the other one
    ((UHD, QHD), (3000, 0, 2000, 1000), None),  # across both: nowhere
    ((UHD,), (0, 0, 3840, 2160), None),  # one monitor, CS2 on it: nowhere
    ((UHD,), None, UHD.rect),  # one monitor, CS2 hidden: there
    ((DARK,), None, None),
])
def test_strip_rect_avoids_cs2(outputs, cs2, where) -> None:
    assert strip_rect(scan(*outputs), cs2) == where


# --- the Tk loops (xvfb) ---------------------------------------------------------


class Recorder:
    shown: list[Any]

    def __init__(self, _root: object) -> None:
        Recorder.shown = []

    def show(self, text: Any, _cs2: Any = None) -> None:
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
    monkeypatch.setattr(_focus, "cs2_rect", lambda: None)
    monkeypatch.setattr(_strip, "outranked", lambda: False)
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
    monkeypatch.setattr(_focus, "cs2_rect", lambda: None)
    clock = iter([1000.0, 1000.0, 1301.0])
    monkeypatch.setattr(_strip, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    _strip.run_setup("Subscribe first.")
    first = Recorder.shown[0]
    assert first.title == "CS2 · fix first"
    assert first.lines == ("Subscribe first.", "The lock returns in 5:00")
    assert Recorder.shown[1:] == [None]


def test_a_higher_lock_outranks_the_strip(monkeypatch, tmp_path) -> None:
    claims: list[Any] = []
    monkeypatch.setattr(_strip, "default_runtime_dir", lambda: tmp_path)
    monkeypatch.setattr(_strip, "live_claims", lambda d: (d == tmp_path / "claims" or None) and tuple(claims))
    assert not _strip.outranked()
    claims.append(SimpleNamespace(app="cs2_guard", rank=120))
    assert not _strip.outranked()
    claims.append(SimpleNamespace(app="tutor_gate", rank=150))
    assert _strip.outranked()


def test_play_hides_the_strip_while_tutor_holds_the_screen(fast, monkeypatch) -> None:
    # kuhy, 2026-12-19: "I have two locks, one for tutor and one for cs2 premier match, why"
    monkeypatch.setattr(_strip, "outranked", lambda: True)
    loading = {"drill": "strafe", "stage": "run", "evidence": {"cs2": True}}
    sessions(monkeypatch, [loading, loading])
    assert _strip.run_play("strafe", {"strafe": "Strafe"}) == (Back.DONE, "session ended")
    assert all(t is None for t in Recorder.shown)

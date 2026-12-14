# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The play phase: watch the coach's session, corner strip when off the game.

The lock is down while a session runs. A worker thread asks the coach for the
live session and xdotool for the focused window every ``PLAY_POLL_S``; the Tk
loop judges each answer (``_play.judge``). The strip (``gatelock.corner_strip``)
shows only while the game is not in front (loading, menus, alt-tabbed, typing
the result), so it never sits over the kill feed mid-round.

``run_setup`` is the short release for a desktop fix the coach asked for.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
import queue
import threading
import time
import tkinter as tk
from typing import TYPE_CHECKING, Final

from gatelock import LockConfig, enumerate_outputs
from gatelock.corner_strip import StripContent, build_corner_strip, corner_rect

from cs2_guard import _coach, _focus
from cs2_guard._constants import NO_CS2_GRACE_S, PLAY_POLL_S, SETUP_GRACE_S
from cs2_guard._play import Back, Watch, judge
from cs2_guard._verdict import decide

if TYPE_CHECKING:
    from gatelock.corner_strip import CornerStrip

_logger: Final = logging.getLogger(__name__)
_TICK_MS: Final = 500
_LOST: Final = object()  # the coach could not be asked this poll


@dataclass
class _State:
    watch: Watch
    names: dict[str, str]
    back: Back = Back.PLAY
    live: dict[str, object] | None = None
    focused: bool | None = None
    lost_since: float | None = None
    answers: queue.Queue[tuple[object, bool | None]] = field(default_factory=queue.Queue)
    stop: threading.Event = field(default_factory=threading.Event)


def _ask(state: _State) -> None:
    while not state.stop.is_set():
        try:
            live: object = _coach.live()
        except _coach.CoachError:
            _logger.warning("the coach did not answer", exc_info=True)
            live = _LOST
        state.answers.put((live, _focus.cs2_focused()))
        state.stop.wait(PLAY_POLL_S)


def _status(state: _State) -> str:
    live, w = state.live or {}, state.watch
    ev = live.get("evidence") if isinstance(live.get("evidence"), dict) else {}
    assert isinstance(ev, dict)
    if live.get("stage") == "score":
        return "Verified. Type the result in the coach app."
    if ev.get("on_map") and state.focused is False:
        return "CS2 is not in front: go back or the lock returns."
    if w.on_map_seen is None:
        return "Loading… the lock returns if the map does not come up."
    return "Back to the drill map, or the lock returns."


def content(state: _State, minutes: int, quota: int) -> StripContent:
    """What the strip says now."""
    live = state.live or {}
    ev = live.get("evidence") if isinstance(live.get("evidence"), dict) else {}
    assert isinstance(ev, dict)
    name = state.names.get(state.watch.drill, state.watch.drill)
    proof = f"active {ev.get('active_min', 0)}/{ev.get('need_min', 0)} min"
    return StripContent(f"CS2 · {name}", (f"{minutes}/{quota} min today", _status(state), proof))


def visible(state: _State) -> bool:
    """Off the game: show. On the map with CS2 in front: hide."""
    live = state.live or {}
    ev = live.get("evidence") if isinstance(live.get("evidence"), dict) else {}
    on_game = isinstance(ev, dict) and bool(ev.get("on_map")) and state.focused is not False
    return not on_game or live.get("stage") == "score"


class _Strip:
    """Builds the strip on demand and tears it down when hidden."""

    def __init__(self, root: tk.Tk) -> None:
        self._root = root
        self._strip: CornerStrip | None = None

    def show(self, text: StripContent | None) -> None:
        if text is None:
            if self._strip is not None:
                self._strip.destroy()
                self._strip = None
            return
        if self._strip is not None and not self._strip.closed:
            self._strip.show(text)
            return
        rect = corner_rect(enumerate_outputs(self._root))
        if rect is None:
            _logger.warning("no live output for the strip")
            return
        self._strip = build_corner_strip(self._root, LockConfig(), text, rect=rect)


def step(state: _State, now: float) -> Back:
    """Judge one answer from the worker (a pure step, for tests)."""
    live, focused = state.answers.get_nowait()
    if live is _LOST:
        state.lost_since = state.lost_since or now
        if now - state.lost_since > NO_CS2_GRACE_S:
            state.watch.why = "the coach stopped answering"
            return Back.RELOCK
        return Back.PLAY
    state.lost_since = None
    state.live = live if isinstance(live, dict) else None
    state.focused = focused
    return judge(state.watch, state.live, now, focused=focused)


def run_play(drill: str, names: dict[str, str]) -> tuple[Back, str]:
    """Watch the session started for ``drill`` until it ends or stalls."""
    state = _State(Watch(pressed=time.monotonic(), drill=drill), names)
    root = tk.Tk()
    root.withdraw()
    strip = _Strip(root)
    threading.Thread(target=_ask, args=(state,), daemon=True).start()

    def tick() -> None:
        try:
            while state.back is Back.PLAY:
                state.back = step(state, time.monotonic())
                verdict = decide()
                if state.back is Back.PLAY and not verdict.locked:
                    state.watch.why = verdict.reason
                    state.back = Back.DONE
                if state.back is Back.PLAY:
                    shown = content(state, verdict.minutes, verdict.quota)
                    strip.show(shown if visible(state) else None)
        except queue.Empty:
            pass
        if state.back is Back.PLAY:
            root.after(_TICK_MS, tick)
        else:
            root.quit()

    root.after(_TICK_MS, tick)
    try:
        root.mainloop()
    finally:
        state.stop.set()
        strip.show(None)
        root.destroy()
    return state.back, state.watch.why


def run_setup(message: str) -> None:
    """Let go for ``SETUP_GRACE_S`` with ``message`` in the corner, then return."""
    root = tk.Tk()
    root.withdraw()
    strip = _Strip(root)
    end = time.monotonic() + SETUP_GRACE_S

    def tick() -> None:
        left = int(end - time.monotonic())
        if left <= 0:
            root.quit()
            return
        strip.show(StripContent("CS2 · fix first", (message, f"The lock returns in {left // 60}:{left % 60:02d}")))
        root.after(1000, tick)

    root.after(0, tick)
    try:
        root.mainloop()
    finally:
        strip.show(None)
        root.destroy()

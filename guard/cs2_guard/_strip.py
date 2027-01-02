# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The play phase: watch the coach's session, corner strip when off the game.

The lock is down while a session runs. A worker thread asks the coach for the
live session and xdotool for the focused window every ``PLAY_POLL_S``; the Tk
loop judges each answer (``_play.judge``). The strip (``gatelock.corner_strip``)
shows only while the game is not in front (loading, menus, alt-tabbed, typing
the result), and only on an output CS2 does not cover (``strip_rect``): CS2
stays on top of everything, the strip goes to the other monitor or nowhere.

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

from gatelock import LockConfig, default_runtime_dir, enumerate_outputs
from gatelock._agent_proof import honoured
from gatelock._claimfile import CLAIMS_DIRNAME
from gatelock._claims import live_claims
from gatelock.corner_strip import StripContent, build_corner_strip

from cs2_guard import _coach, _flutter, _focus
from cs2_guard._constants import NO_CS2_GRACE_S, PLAY_POLL_S, RANK_CS2_GUARD, SETUP_GRACE_S
from cs2_guard._play import Back, Watch, judge
from cs2_guard._verdict import decide

if TYPE_CHECKING:
    from collections.abc import Callable

    from gatelock import OutputRect, OutputScan
    from gatelock.corner_strip import CornerStrip

    from cs2_guard._flutter import Corner
    from cs2_guard._focus import Rect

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
    cs2_rect: Rect | None = None  # written by the worker, read by the Tk loop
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
        state.cs2_rect = _focus.cs2_rect()
        state.answers.put((live, _focus.cs2_focused()))
        state.stop.wait(PLAY_POLL_S)


def _status(state: _State) -> str:
    live, w = state.live or {}, state.watch
    ev = live.get("evidence") if isinstance(live.get("evidence"), dict) else {}
    assert isinstance(ev, dict)
    if live.get("stage") == "score":
        return "✓ ⌨ Result"
    if ev.get("on_map") and state.focused is False:
        return "⚠ Alt-Tab → 🔒"
    if isinstance(hint := live.get("hint"), str) and hint:  # the coach's next step (DM: queue)
        return hint
    if w.on_map_seen is None:
        return "⏳ Loading → 🔒"
    return "↩ Map · 🔒"


def content(
    state: _State, minutes: int, quota: int, games: tuple[int, int] | None = None
) -> StripContent:
    """What the strip says now.

    ``games`` (made, asked): the lock is held by game minutes only (drills paid, kuhy
    2026-12-19: "why does it show 24/130 min today"), so the line says what is owed.
    """
    live = state.live or {}
    ev = live.get("evidence") if isinstance(live.get("evidence"), dict) else {}
    assert isinstance(ev, dict)
    name = state.names.get(state.watch.drill, state.watch.drill)
    proof = f"active {ev.get('active_min', 0)}/{ev.get('need_min', 0)} min"
    if isinstance(block := live.get("block"), list) and len(block) == 2:  # a long day in blocks (coach.blocks)
        proof = f"block {block[0]}/{block[1]} · {proof}"
    day = f"{minutes}/{quota} min today"
    if games is not None:
        day = f"Ranked: {games[0]}/{games[1]} min"
    return StripContent(f"CS2 · {name}", (day, _status(state), proof))


def visible(state: _State) -> bool:
    """Off the game: show. On the map with CS2 in front: hide, unless the coach has a hint
    (DM: a rule he is breaking); the strip is on an output CS2 does not cover."""
    live = state.live or {}
    ev = live.get("evidence") if isinstance(live.get("evidence"), dict) else {}
    on_game = isinstance(ev, dict) and bool(ev.get("on_map")) and state.focused is not False
    return not on_game or live.get("stage") == "score" or bool(live.get("hint"))  # off CS2's screen


def outranked() -> bool:
    """A higher-ranked lock (tutor, 150) holds the screen: the session gives way to it (kuhy, 2026-12-19:
    "I have two locks, one for tutor and one for cs2 premier match, why")."""
    claims = honoured(live_claims(default_runtime_dir() / CLAIMS_DIRNAME))
    return any(c.rank > RANK_CS2_GUARD for c in claims)


def _overlaps(rect: OutputRect, cs2: Rect) -> bool:
    x, y, w, h = cs2
    return (rect.x < x + w and x < rect.x + rect.width
            and rect.y < y + h and y < rect.y + rect.height)


def strip_rect(scan: OutputScan, cs2: Rect | None) -> OutputRect | None:
    """The output for the strip: one CS2 does not cover, secondary first.

    CS2 opens on the primary output, so a secondary one is taken even before
    its window is up. None when every live output shows CS2: the game stays on
    top and the strip waits.
    """
    live = sorted(scan.live, key=lambda output: output.primary)
    for output in live:
        if output.rect is not None and (cs2 is None or not _overlaps(output.rect, cs2)):
            return output.rect
    return None


class _Strip:
    """Builds the strip on demand, moves it off CS2, tears it down when hidden."""

    def __init__(self, root: tk.Tk) -> None:
        self._root = root
        self._strip: CornerStrip | None = None
        self._rect: OutputRect | None = None

    def show(self, text: StripContent | None, cs2: Rect | None = None) -> None:
        rect = None if text is None else strip_rect(enumerate_outputs(self._root), cs2)
        if self._strip is not None and (rect != self._rect or self._strip.closed):
            self._strip.destroy()
            self._strip = None
        self._rect = rect
        if text is None:
            return
        if rect is None:
            _logger.info("no output free of CS2 for the strip")
            return
        if self._strip is not None:
            self._strip.show(text)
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
    threading.Thread(target=_ask, args=(state,), daemon=True).start()
    try:
        _hold(lambda strip: _turn(state, strip), _TICK_MS)
    finally:
        state.stop.set()
    return state.back, state.watch.why


def _turn(state: _State, strip: Corner) -> bool:
    """Judge what came in and say it on the strip; False once the phase is over."""
    try:
        while state.back is Back.PLAY:
            state.back = step(state, time.monotonic())
            # a higher lock (tutor) is up: drop the session now, the gate queues behind it and
            # re-arms when it ends (kuhy, 2026-12-19: "it should be dropped when another lock is
            # going on ... it should restart once higher priority lock finishes")
            if state.back is Back.PLAY and outranked():
                state.watch.why = "a higher-ranked lock is up"
                state.back = Back.RELOCK
            verdict = decide()
            if state.back is Back.PLAY and not verdict.locked:
                state.watch.why = verdict.reason
                state.back = Back.DONE
            if state.back is Back.PLAY:
                games = (verdict.games, verdict.games_ask)
                owed = verdict.reason == "game minutes owed"
                shown = content(state, verdict.minutes, verdict.quota, games if owed else None)
                strip.show(shown if visible(state) else None, state.cs2_rect)
    except queue.Empty:
        pass
    return state.back is Back.PLAY


def _hold(turn: Callable[[Corner], bool], pause_ms: int) -> None:
    """Run ``turn`` with a strip every ``pause_ms`` until it says False."""
    _flutter.WINDOWS.show(
        lambda: _flutter.hold(turn, pause_ms / 1000),
        lambda: _hold_tk(turn, pause_ms),
    )


def _hold_tk(turn: Callable[[Corner], bool], pause_ms: int) -> None:
    root = tk.Tk()
    root.withdraw()
    strip = _Strip(root)

    def tick() -> None:
        if turn(strip):
            root.after(pause_ms, tick)
        else:
            root.quit()

    root.after(0, tick)
    try:
        root.mainloop()
    finally:
        strip.show(None)
        root.destroy()


def run_setup(message: str) -> None:
    """Let go for ``SETUP_GRACE_S`` with ``message`` in the corner, then return."""
    end = time.monotonic() + SETUP_GRACE_S

    def turn(strip: Corner) -> bool:
        left = int(end - time.monotonic())
        if left > 0:
            strip.show(
                StripContent("CS2 · ⚠ Fix", (message, f"🔒 {left // 60}:{left % 60:02d}")),
                _focus.cs2_rect(),
            )
        return left > 0

    _hold(turn, 1000)

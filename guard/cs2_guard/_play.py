# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""While a session runs the lock is down; this says when it must come back.

After the start press the lock closes and the coach's session is watched
(``coach.practice --live`` every few seconds). The lock returns
(``Back.RELOCK``) when the PC is clearly not being used for CS2 practice:

* CS2 gone for longer than ``NO_CS2_GRACE_S`` (after the map was reached;
  before that the launch grace covers it, e.g. the coach restarting CS2);
* the drill map (a competitive map for a match) not reached within
  ``LAUNCH_GRACE_S`` (``MATCH_LAUNCH_GRACE_S``) of the press;
* was on the map, now off it for ``OFF_MAP_GRACE_S`` without the session
  ending (the coach ends a verified session when the player leaves);
* on the map but no new active minute for ``IDLE_GRACE_S``;
* on the map but CS2 not the focused window for ``FOCUS_GRACE_S``;
* waiting for the typed result (stage ``score``) longer than ``SCORE_GRACE_S``.

When a drill's minutes are in, the coach logs it and starts the next one
itself: a new drill id in the session restarts every grace, as a press would.
No session any more is ``Back.DONE``: the gate re-judges the day (quota met:
open; minutes still owed: the lock again). Pure logic: the clock, the session
and the focus come in as arguments.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from cs2_guard._constants import (
    FOCUS_GRACE_S,
    IDLE_GRACE_S,
    LAUNCH_GRACE_S,
    MATCH,
    MATCH_LAUNCH_GRACE_S,
    NO_CS2_GRACE_S,
    OFF_MAP_GRACE_S,
    SCORE_GRACE_S,
)


class Back(Enum):
    """What the play phase does next."""

    PLAY = "play"
    DONE = "done"
    RELOCK = "relock"


@dataclass
class Watch:
    """What the play phase remembers between polls (monotonic seconds)."""

    pressed: float
    drill: str = ""
    cs2_seen: float | None = None
    on_map_seen: float | None = None
    last_active: int = -1
    active_since: float = 0.0
    focused_at: float = 0.0
    score_since: float | None = None
    why: str = ""

    def __post_init__(self) -> None:
        """Every grace counts from the press until something better is seen."""
        self.active_since = self.focused_at = self.pressed


def _ev(live: dict[str, object]) -> dict[str, object]:
    ev = live.get("evidence")
    return ev if isinstance(ev, dict) else {}


def _relock(w: Watch, why: str) -> Back:
    w.why = why
    return Back.RELOCK


def _restart(w: Watch, now: float) -> None:
    """Every grace counts again from `now`, as after a press."""
    w.pressed = w.active_since = w.focused_at = now
    w.cs2_seen = w.on_map_seen = w.score_since = None
    w.last_active = -1


def judge(w: Watch, live: dict[str, object] | None, now: float, *, focused: bool | None) -> Back:
    """One poll. ``focused``: CS2 has the input focus (None: cannot tell)."""
    if live is None:
        w.why = "session ended"
        return Back.DONE
    drill = str(live.get("drill") or w.drill)
    if w.drill and drill != w.drill:  # the coach moved on to the next drill: a fresh start
        _restart(w, now)
    w.drill = drill
    ev = _ev(live)
    if live.get("stage") == "score":
        w.score_since = w.score_since if w.score_since is not None else now
        if now - w.score_since > SCORE_GRACE_S:
            return _relock(w, "the result was not typed")
        return Back.PLAY
    if ev.get("cs2"):
        w.cs2_seen = now
    elif w.cs2_seen is not None and w.on_map_seen is not None and now - w.cs2_seen > NO_CS2_GRACE_S:
        return _relock(w, "CS2 closed")
    if ev.get("on_map"):
        return _on_map(w, ev, now, focused=focused)
    if w.on_map_seen is None:
        grace = MATCH_LAUNCH_GRACE_S if w.drill == MATCH else LAUNCH_GRACE_S
        if now - w.pressed > grace:
            return _relock(w, "the map was not reached")
        return Back.PLAY
    if now - w.on_map_seen > OFF_MAP_GRACE_S:
        return _relock(w, "left the map")
    return Back.PLAY


def _on_map(w: Watch, ev: dict[str, object], now: float, *, focused: bool | None) -> Back:
    if w.on_map_seen is None:  # just arrived: idle and focus count from here
        w.active_since = w.focused_at = now
    w.on_map_seen = now
    active = ev.get("active_min")
    if isinstance(active, int) and active > w.last_active:
        w.last_active, w.active_since = active, now
    if focused is not False:
        w.focused_at = now
    if now - w.focused_at > FOCUS_GRACE_S:
        return _relock(w, "CS2 not in front")
    if now - w.active_since > IDLE_GRACE_S:
        return _relock(w, "no input on the map")
    return Back.PLAY

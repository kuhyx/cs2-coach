"""A ranked match he queued on his own opens a match session (kuhy, 2026-12-18, "how do you plan
to enforce filling those 3 hours of games?", then "a + b please"), and ends once he is off it.

Split out of coach.practice; it calls back into practice (late import) for the session state, so
patches on practice's names (finish, _samples, _save_active) still apply.
"""
from __future__ import annotations

import time
from datetime import date

from coach import cs2ctl, history, peekserver

AUTO_END_S = 90.0  # an auto match session: this long off its match, it ends (credited, logged)
LAST_GSI: list[dict | None] = [None]
ARRIVED: dict = {"posts": 0, "map": None, "t": None}  # GSI's map and when it came up


def arrival(s: dict) -> float | None:
    """When GSI's map came up, as this process saw it: None for the map it found at its first
    post (it may be the map a drill left him on)."""
    if s.get("map") != ARRIVED["map"] or not ARRIVED["posts"]:
        ARRIVED.update(map=s.get("map"), t=s["t"] if ARRIVED["posts"] else None)
    ARRIVED["posts"] += 1
    return ARRIVED["t"]


def open_(s: dict, arrived: float | None) -> dict | None:
    """A ranked match (Premier, Competitive, Wingman) he queued on his own: a match session
    opens itself, so its minutes pay the lock and its game minutes without the lock's ▶.
    Only on a map he reached after the last session ended (a drill leaves him on its map), not
    a Workshop map, not with the coach's server up, not while CS2 plays a demo."""
    from coach import practice as P
    mp = str(s.get("map") or "")
    if not (s.get("me") and s.get("mode") in P.MATCH["launch"]["modes"] and mp and "workshop" not in mp):
        return None
    if arrived is None or arrived <= last_end() or peekserver.running() or cs2ctl.demo_open():
        return None
    a = {"drill": P.MATCH["id"], "auto": True, "started": time.time(), "date": date.today().isoformat(),
         "for": None, "how": "auto", "map": mp, "id": None, "mode": None, "modes": [s["mode"]], "exec": None,
         "stage": "run", "cmd": None, "server": None, "minutes": P.MATCH["minutes"], "then": None, "block": None}
    P._save_active(a)
    P.SAMPLES.write_text("")
    return a


def last_end() -> float:
    """When the last session ended (its history line), 0 if never."""
    try:
        return history.HISTORY.stat().st_mtime
    except OSError:
        return 0.0


def end(a: dict, grace: float) -> bool:
    """End auto match session `a` once off its match for `grace` s (0: off it now, or GSI quiet).
    True if it ended: credited, a verified one logged like a ▶ match, else partial or dropped."""
    from coach import practice as P

    def on_match(s: dict) -> bool:
        return P._on_target(a, s) and s.get("map") == a["map"]

    samples, now = P._samples(), time.time()
    last = max((x["t"] for x in samples if on_match(x)), default=a["started"])
    if not grace:
        if samples and on_match(samples[-1]) and now - samples[-1]["t"] <= P.GSI_ALIVE:
            return False
    elif now - last < grace:
        return False
    try:
        P.finish()
    except P.PracticeError:
        P._save_active(None)  # nothing countable: no minutes, no shots
    return True

"""Rule deathmatch: time out of CS2 is not DM time (review 1798637763: at t=199.1 he was on the
desktop with the strip over it and died in game; the score had 27 first shots on that map, the
strip 23, and the away time stayed in the kills per 10 minutes).

note() keeps each stretch CS2 was not the window in front as [from, to] in data/dmaway.json, for
one session (keyed by its start): from the first look that saw him away to the last one (an unknown
window is no look away: front()). Light imports only: the strip runs on the
system Python. The strip looks every FRONT_S, coach.dmblock.watch on
each live poll, also once his minutes are in. A stretch still open runs to now.

coach.dmdrill.judge cuts them out of its windows and clicks (apply), so out of the maps' minutes,
the first shots, the bursts and the kills per 10 minutes, and keeps them in rules ("away_t", and
"away_deaths", each death inside one); the session review's replay (coach.dmshots.of) and its
stills (coach.reviewframes) cut by the same "away_t". His minutes that pay the lock
(coach.practice's active_min) are not touched.
"""
from __future__ import annotations

import fcntl
import json
import subprocess
import time

from coach import cs2ctl
from coach.paths import ROOT

STATE = ROOT / "data" / "dmaway.json"
GAP_S = 15.0  # no look for this long (nothing polling): what was between is not known to be away

Span = tuple[float, float]


def _read() -> dict:
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def front() -> bool:
    """CS2's window is the one in front (unknown: True, no nudge, no time off, the strip stays)."""
    try:
        act = subprocess.run(["xdotool", "getactivewindow"], capture_output=True, text=True, timeout=5,
                             check=False).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return True
    if not act:  # the query failed: unknown
        return True
    if win := cs2ctl.cs2_window():
        return act == win
    hidden = cs2ctl.cs2_window(visible=False)  # on another workspace: away; not found: unknown
    return hidden is None or act == hidden


def note(started: float, front: bool, now: float) -> None:
    """One look at the window in front, during the session that began at `started`."""
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with STATE.with_suffix(".lock").open("w") as f:  # the strip and the polls write at once
        fcntl.flock(f, fcntl.LOCK_EX)
        s = _read()
        if s.get("started") != started:
            s = {"started": started, "spans": [], "open": False}
        if not front:
            if s["open"] and now - s["spans"][-1][1] <= GAP_S:
                s["spans"][-1][1] = max(s["spans"][-1][1], now)
            else:
                s["spans"].append([now, now])
            s["open"] = True
        elif s["open"]:
            s["open"] = False
        else:
            return
        tmp = STATE.with_suffix(".tmp")
        tmp.write_text(json.dumps(s))
        tmp.replace(STATE)


def spans(started: float, now: float | None = None) -> list[Span]:
    """The running session's stretches; one still open and just looked at runs to now."""
    s, now = _read(), now or time.time()
    if s.get("started") != started:
        return []
    out = [(float(x), float(b)) for x, b in s["spans"]]
    if s["open"] and now - out[-1][1] <= GAP_S:
        out[-1] = (out[-1][0], now)
    return out


def of(rec: dict) -> list[Span]:
    """A recorded session's stretches (rules "away_t"); none for one that kept none."""
    got = ((rec.get("evidence") or {}).get("rules") or {}).get("away_t") or []
    return [(float(x), float(b)) for x, b in got]


def inside(t: float, away: list[Span]) -> bool:
    return any(x <= t <= b for x, b in away)


def cut(wins: list[Span], away: list[Span]) -> list[Span]:
    """The windows without the stretches."""
    out = list(wins)
    for x, b in away:
        out = [p for lo, hi in out for p in ((lo, min(hi, x)), (max(lo, b), hi)) if p[1] > p[0]]
    return out


def apply(away: list[Span], on_map_s: float, wins: list[Span],
          clicks: list[tuple[float, str, str]]) -> tuple[float, list[Span], list[tuple[float, str, str]]]:
    """judge()'s on-map seconds, windows and clicks without the stretches."""
    if not away:
        return on_map_s, wins, clicks
    left = cut(wins, away)
    gone = sum(b - x for x, b in wins) - sum(b - x for x, b in left)
    return on_map_s - gone, left, [c for c in clicks if not inside(c[0], away)]


def keep(away: list[Span], dead: list[Span]) -> dict:
    """rules' "away_t" and "away_deaths" (`dead`: coach.dmdead.spans); nothing when he never left."""
    if not away:
        return {}
    return {"away_t": [[round(x, 2), round(b, 2)] for x, b in away],
            "away_deaths": [round(x, 2) for x, _ in dead if inside(x, away)]}

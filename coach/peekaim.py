"""The height correction before a rep (idea 1797866339-3; plugins/PeekReplay/PeekReplay.Aim.cs).

Review 1797866339: Catwalk was 1.8 to 6.0° low on 9 of 9 reps and Upper Tunnel 2.5 to 7.1° high, and coach.peekbias's
word only replaced the result of a lost or body-first rep. Once a spot's last REPS sight_dpitch (+ = too high) are all
to one side and average ON_DEG or more, the one sentence before its rep is "AIM HIGHER 4°" / "AIM LOWER 3°" instead
of "Stop, head: n/2" (not on a stop-check or swing rep), until they average under OFF_DEG to that side.

checks() is the e2e's: each rep logs the values it was told from and the correction they give.
"""
from __future__ import annotations

import math

from coach.peekpool import AWAY

REPS, ON_DEG, OFF_DEG = 3, 2.0, 1.0  # the plugin's AimReps, AimOnDeg, AimOffDeg
TOLD = "each rep's aim correction follows its spot's last 3 crosshair heights (none under 1°, one from 2° to one side)"
RUNNING = "each rep's aim_vals are the last 3 sight_dpitch of its spot before it"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _sign(v: float) -> int:
    return (v > 0) - (v < 0)


def side(last: list[float], was: int) -> int:
    """+1 too high, -1 too low, 0 nothing to tell, from the last values and the side told before them."""
    if len(last) < REPS:
        return 0
    mean = round(sum(last) / len(last), 2)
    if was * mean < OFF_DEG:
        was = 0
    return _sign(mean) if abs(mean) >= ON_DEG and all(_sign(v) == _sign(mean) for v in last) else was


def degrees(last: list[float]) -> int:
    """The whole degrees told for the values, + = too high."""
    mean = sum(last) / len(last)
    return _sign(mean) * math.floor(abs(mean) + 0.5)


def sentence(deg: int) -> str:
    return f"AIM {'LOWER' if deg > 0 else 'HIGHER'} {abs(deg)}°"


def told(values: list[float]) -> str | None:
    """The sentence before the rep that follows these sight_dpitch values of one spot, None for the usual one."""
    was = 0
    for i in range(len(values)):
        was = side(values[max(0, i + 1 - REPS):i + 1], was)
    return sentence(degrees(values[-REPS:])) if was else None


def _told_ok(r: dict) -> bool:
    vals, deg, hud = r.get("aim_vals"), r.get("aim"), r.get("aim_hud")
    if not isinstance(vals, list) or len(vals) > REPS or not all(map(_num, vals)):
        return False
    mean = round(sum(vals) / len(vals), 2) if vals else 0.0
    if deg is None:
        return hud is None and side(vals, 0) == 0
    return (len(vals) == REPS and abs(mean) >= OFF_DEG and deg == degrees(vals)
            and hud in (None, sentence(deg)))


def _running(reps: list[dict]) -> bool:
    last: dict[tuple, list[float]] = {}
    for r in reps:
        k = (r.get("session"), r.get("map"), r.get("label"))
        vals = r.get("aim_vals")
        if not isinstance(vals, list) or vals != last.get(k, vals):
            return False
        counted = r.get("result") not in AWAY and _num(r.get("sight_dpitch"))
        last[k] = [*vals, r["sight_dpitch"]][-REPS:] if counted else vals
    return True


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    reps = [r for r in rows if "result" in r]
    return [(TOLD, bool(reps) and all(map(_told_ok, reps))), (RUNNING, bool(reps) and _running(reps))]

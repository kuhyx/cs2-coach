"""His crosshair height bias per spot (plugins/PeekReplay/PeekReplay.Bias.cs), [1797684198-3].

Review 1797684198: on Upper Tunnel with the P250 his crosshair was too high as the bot came up the stairs, about
half a body above the head; the rows had sight_dpitch but the HUD only said win or lose. Every rep row now
logs "sight_on_deg" (how many degrees off the head's middle still count as on it at his first sight's distance:
atan(7.5 / dist) within 0.4 to 2.5, XhairReplay's Aim.OnDeg) and "bias": [mean sight_dpitch, reps] over this spot's
reps in the session and map so far, this one included (+ = too high). A head-first rep with |sight_dpitch| under
sight_on_deg is left out (it was on the head); a rep away (timeout_afk) or without a sight is too. HUD budget:
no new line or flash: a "lost" rep, or a win with the body first, says it in its own headline once the spot has
3 counted reps and the mean is 1 degree or more: "LOST, crosshair avg 1.8° HIGH here: aim lower" (told()).

checks() is the e2e's: sight_on_deg is logged exactly when the rep had a sight, and "bias" is the rows' running mean.
"""
from __future__ import annotations

import math

from coach.peekpool import AWAY

ON_MIN, ON_MAX = 0.4, 2.5  # PeekReplay.Bias.cs OnDegAt
SHOW_DEG = 1.0             # BiasShowDeg
MIN_REPS = 3               # BiasMinReps
TOL = 0.11                 # the plugin rounds the mean to 0.1


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


LOGGED = "every rep with a sight logs sight_on_deg (0.4 to 2.5), one without logs none"
RUNNING = "each rep's bias is the mean sight_dpitch of its spot's reps so far, head hits on the head left out"


def on_deg(dist: float) -> float:
    """How far off the head's middle still counts as on it at dist units."""
    return ON_MAX if dist <= 0 else min(max(math.degrees(math.atan(7.5 / dist)), ON_MIN), ON_MAX)


def counts(r: dict) -> bool:
    """A rep that goes into the mean: sighted, not away, not a head-first hit on the head."""
    return (r.get("result") not in AWAY and _num(r.get("sight_dpitch")) and _num(r.get("sight_on_deg"))
            and not (r.get("head_first") is True and abs(r["sight_dpitch"]) < r["sight_on_deg"]))


def told(mean: float, reps: int, won: bool = False) -> str | None:
    """The headline of a lost rep (or a body-first win) once the spot's bias is clear, else None."""
    if reps < MIN_REPS or abs(mean) < SHOW_DEG:
        return None
    return ("WON, body first: not counted" if won else "LOST") + \
        f", crosshair avg {abs(mean):.1f}° " + ("HIGH here: aim lower" if mean > 0 else "LOW here: aim higher")


def running(reps: list[dict]) -> list[list[float] | None]:
    """The bias each rep should log, in order: [mean, n] of its (session, map, label) so far, None with none."""
    by: dict[tuple, list[float]] = {}
    out: list[list[float] | None] = []
    for r in reps:
        k = (r.get("session"), r.get("map"), r.get("label"))
        if counts(r):
            by.setdefault(k, []).append(r["sight_dpitch"])
        v = by.get(k)
        out.append([round(sum(v) / len(v), 1), len(v)] if v else None)
    return out


def _on_ok(r: dict) -> bool:
    od = r.get("sight_on_deg")
    if "sight_on_deg" not in r:
        return False
    return od is None if r.get("sight_gt") is None else _num(od) and ON_MIN - 0.01 <= od <= ON_MAX + 0.01


def _same(got: object, want: list[float] | None) -> bool:
    if want is None:
        return got is None
    return isinstance(got, list) and len(got) == 2 and all(map(_num, got)) and got[1] == want[1] and abs(got[0] - want[0]) <= TOL


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    reps = [r for r in rows if "result" in r]
    return [(LOGGED, bool(reps) and any(_num(r.get("sight_on_deg")) for r in reps) and all(map(_on_ok, reps))),
            (RUNNING, bool(reps) and all(_same(r.get("bias"), w) for r, w in zip(reps, running(reps))))]

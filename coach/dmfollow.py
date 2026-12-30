"""Rule deathmatch: his follow-up taps, the presses after the first shot of a fight (review 1797867452:
1113 presses, 260 first shots; a click within 500 ms of the last one was never checked for movement,
so he could stop for the first tap and strafe through the second without it showing).

coach.dmshots' replay (the strip's, coach.dmlast.Live over his keys with his gun's top speed) names
every later press of an engagement, alive, too: on the move when his replayed speed is over 34 % of
the gun's top speed, as a moving first shot. Info only, no gate, nothing on screen (HUD budget):
taps() gives coach.dmshots.first "follow_ups" and "follow_moving_pct" (the session review sees them
in its first shots), keep() puts them in rules, line() in the review line, live() in the between-maps
line on his console (coach.dmhint, coach.dmconsole). keep() and line() also carry the presses that were
neither first shot nor follow-up, those on an empty magazine (coach.dmempty).
"""
from __future__ import annotations

from coach import dmempty

Win = tuple[float, float]


def taps(follow: list[tuple[int, bool]], wins: list[Win], skip: list[Win]) -> dict:
    """The follow-ups ((X time ms, on the move)) inside the windows, none in a no-shot drill's."""
    mine = [m for t, m in follow if any(a <= t / 1000 <= b for a, b in wins) and not any(a <= t / 1000 <= b for a, b in skip)]
    return {"follow_ups": len(mine), "follow_moving_pct": round(100 * sum(mine) / len(mine), 1) if mine else None}


def keep(first: dict) -> dict:
    """rules' "follow_ups" and "follow_moving_pct" (None: no follow-up tap)."""
    return {"follow_ups": first.get("follow_ups", 0), "follow_moving_pct": first.get("follow_moving_pct"), **dmempty.keep(first)}


def line(rules: dict) -> str:
    """The review line's part: "; follow-up taps on the move 41.2 % (of 853, info)", "" with none."""
    if (p := rules.get("follow_moving_pct")) is None:
        return dmempty.line(rules)
    return f"; follow-up taps on the move {p} % (of {rules.get('follow_ups')}, info)" + dmempty.line(rules)


def live(rules: dict) -> str:
    """The between-maps console line's part, " · Follow-up taps on the move 41 %", "" with none."""
    return "" if (p := rules.get("follow_moving_pct")) is None else f" · Follow-up taps on the move {p:.0f} %"

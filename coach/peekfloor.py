"""Peek drill gate, its per-spot floor (review 1797710335: head first passed while Underpass was 6 head-first wins
in 20 and TRamp 7 in 15; one easy group of spots, 8 of 8, hid two spots that weren't won). Idea 1797710335-1,
the trade drill's rule (coach.tradefloor) for peeks.

The gate (drills/drill/peeks.json): head_first_won_pct >= TARGET AND every spot with FLOOR_REPS or more reps this
session won head first (an AWP or Scout one-shot kill too) on at least FLOOR_PCT % of them. A spot's reps are the ones the metric counts (coach.peekwon:
the top stage's, inside the drill windows, no away) and a rep is a win by the metric's own rule (the `won`
function it is handed), so a later change of that rule moves the floor with it. Under the floor the session's
head_first_won_pct is held at CAP, under the gate, the way coach.tradefloor holds traded_pct: the logged value
fails the gate in every place that decides a pass (coach.today.gate_passed, the app's gateStatus, its progress
dots, coach.review's streak), one rule. The score keeps "held_from" (the % before) and "under_floor", the spots
that broke it, "Underpass 6/20" each, for the coach's report line. Rows with no spot (an older plugin) have none.
"""
from __future__ import annotations

from collections.abc import Callable

FLOOR_PCT = 34.0       # every spot with FLOOR_REPS+ counted reps won head first at least this
FLOOR_REPS = 4
CAP = 54.9             # head_first_won_pct while a spot is under the floor: under the gate (55)


def under(top: list[dict], won: Callable[[dict], bool]) -> list[str]:
    """The spots with FLOOR_REPS+ of the counted reps `top` won (by `won`) under FLOOR_PCT %, "Underpass 6/20",
    in spot order."""
    by: dict[object, list[dict]] = {}
    for r in top:
        k = r["spot"] if r.get("spot") is not None else r.get("label")
        if k is not None:
            by.setdefault(k, []).append(r)
    out = []
    for k, rs in sorted(by.items(), key=lambda kv: str(kv[0]).zfill(4)):
        n = sum(map(won, rs))
        if len(rs) >= FLOOR_REPS and 100 * n < FLOOR_PCT * len(rs):
            out.append(f"{rs[-1].get('label') or f'spot {k}'} {n}/{len(rs)}")
    return out


def gate(pct: float | None, top: list[dict], won: Callable[[dict], bool]) -> dict:
    """head_first_won_pct (`pct`, over the counted reps `top`) held at CAP while a spot is under the floor,
    "under_floor" and, when held, "held_from"."""
    low = under(top, won)
    if low and pct is not None and pct > CAP:
        return {"head_first_won_pct": CAP, "held_from": pct, "under_floor": low}
    return {"head_first_won_pct": pct, "under_floor": low}


def line(g: dict) -> str | None:
    """The coach's report line for a peek session's score `g`: its spots under the floor, None if none."""
    low = g.get("under_floor")
    if not low:
        return None
    held = f", head-first wins {g['held_from']:g} % held at {CAP:g}" if g.get("held_from") is not None else ""
    return f"spots under {FLOOR_PCT:.0f} % head-first wins ({FLOOR_REPS}+ reps): {', '.join(low)}{held}"

"""Trade drill gate, its per-spot floor (review 1797609737: 88 % on 7 spots hid 33 % on 3, spot 2
Bombsite A 6/20; a session could pass 60 % overall without ever learning one swing).

The gate (drills/drill/trade.json): traded >= 60 % of the full-speed reps AND every spot with FLOOR_REPS
or more of them traded >= FLOOR_PCT %. A spot's reps are counted as traded_pct counts them: the same
reps coach.tradedrill.score puts in it. Under the floor the session's traded_pct is held at CAP, under
the gate, the way session_math.counter_gate holds the strafe drill's and dmcounter.gate DM's: the
logged value then fails it in every place that decides a pass (coach.today.gate_passed, its twin app
logic.dart gateStatus, the app's progress dots, coach.review's streak), one rule. The score keeps
"held_from" (the % before) and "under_floor", the spots that broke it, "Bombsite A 2/13" each,
for the coach's report line (coach.review).
"""
from __future__ import annotations

FLOOR_PCT = 34.0       # every spot with FLOOR_REPS+ counted reps traded at least this
FLOOR_REPS = 4
CAP = 59.9             # traded_pct while a spot is under the floor: under the gate (60)
PREFIX = "Mate down at "


def under(top: list[dict]) -> list[str]:
    """The spots with FLOOR_REPS+ of the counted reps `top` traded under FLOOR_PCT %, "Bombsite A 2/13",
    in spot order."""
    by: dict[object, list[dict]] = {}
    for r in top:
        by.setdefault(r.get("spot"), []).append(r)
    out = []
    for k, rs in sorted(by.items(), key=lambda kv: (kv[0] is None, str(kv[0]).zfill(4))):
        won = sum(bool(r.get("traded")) for r in rs)
        if len(rs) >= FLOOR_REPS and 100 * won < FLOOR_PCT * len(rs):
            name = str(rs[-1].get("label") or f"spot {k}").removeprefix(PREFIX)
            out.append(f"{name} {won}/{len(rs)}")
    return out


def gate(pct: float | None, top: list[dict]) -> dict:
    """traded_pct (`pct`, over the counted reps `top`) held at CAP while a spot is under the floor,
    "under_floor" and, when held, "held_from"."""
    low = under(top)
    if low and pct is not None and pct > CAP:
        return {"traded_pct": CAP, "held_from": pct, "under_floor": low}
    return {"traded_pct": pct, "under_floor": low}


def line(g: dict) -> str | None:
    """The coach's report line for a trade session's score `g`: its spots under the floor, None if none."""
    low = g.get("under_floor")
    if not low:
        return None
    held = f", traded {g['held_from']} % held at {CAP}" if g.get("held_from") is not None else ""
    return f"spots under {FLOOR_PCT:.0f} % ({FLOOR_REPS}+ full-speed reps): {', '.join(low)}{held}"

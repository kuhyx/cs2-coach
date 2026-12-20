"""Trade drill: the killer holds his spot through the fight (plugins/TradeDrill/TradeDrill.Hold.cs).

kuhy, 2026-12-19, Mirage spot 2/2 (Underpass, killer 951 u off): "it is literally impossible to do spot 2/2 when the
bot goes the fuck away". From bot_stop 0 the game's bot AI walked the killer 41-447 u off his spot (the session's
demo), out of sight of the hint's swing point, and 12 of 41 reps ended missed_unseen. As the peeks drill's leash
(coach.peekleash), from the cue the killer stays within HOLD_U of where he stood then: each rep row logs "hold_u",
"killer_off" (his farthest before a pull, null with no cue) and "killer_pulls". A spot with no sight of him within 250 u (swing_u null) is not held (killer_off null): only the AI
walking into view shows him there.
"""
from __future__ import annotations

HOLD_U = 48.0      # TradeDrill.Hold.cs HoldU
SLACK_U = 16.0     # one tick's step of a running bot past the edge before the pull
CHECK = f"the killer held his spot: every cued rep logged killer_off, never past {HOLD_U:g} u + one step"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def held(r: dict) -> bool:
    """The rep's killer stayed within the hold (a rep with no cue: killer_off null)."""
    off = r.get("killer_off")
    if r.get("secs") is None or (r.get("los_from_start") is False and r.get("swing_u") is None):
        return off is None
    return _num(off) and _num(r.get("hold_u")) and off <= r["hold_u"] + SLACK_U and _num(r.get("killer_pulls"))


def hold_score(reps: list[dict]) -> dict:
    """For the review: the killer's farthest step off his spot and the reps that pulled him; None before the hold."""
    rs = [r for r in reps if _num(r.get("killer_off"))]
    if not rs:
        return {"killer_off_max": None, "killer_pulled_reps": None}
    return {"killer_off_max": max(r["killer_off"] for r in rs),
            "killer_pulled_reps": sum(_num(r.get("killer_pulls")) and r["killer_pulls"] > 0 for r in rs)}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's hold check over its rep rows."""
    return [(CHECK, bool(reps) and all(held(r) for r in reps))]

"""Trade drill: the killer holds his spot through the fight (plugins/TradeDrill/TradeDrill.Hold.cs).

kuhy, 2026-12-19, Mirage spot 2/2 (Underpass, killer 951 u off): "it is literally impossible to do spot 2/2 when the
bot goes the fuck away". From bot_stop 0 the game's bot AI walked the killer 41-447 u off his spot (the session's
demo), out of sight of the hint's swing point, and 12 of 41 reps ended missed_unseen. As the peeks drill's leash
(coach.peekleash), then as the player's own (coach.tradeleash), from the cue the killer stays within HOLD_U of his spot
(review 1797711430, idea 1797711430-0: the first 48 u let him run off once hurt, "4 to 26 HP after 72 to 94 damage"; a
step past it stops him at that edge, idea 1798832249-3: back onto the spot itself was a 24 u jump of his head): each
rep row logs "hold_u", "killer_drift_u" (his farthest from the spot before a pull, null with no cue; "killer_off" in
rows before), "killer_pulls" (ticks that pulled him) and "pull_u" (the farthest one pull moved him; rows before have
none). A spot with no sight of him within 250 u (swing_u null) is not held (null): only the AI walking into view
shows him there.
"""
from __future__ import annotations

HOLD_U = 24.0      # TradeDrill.Hold.cs HoldU
SLACK_U = 16.0     # one tick's step of a running bot past the edge before the pull
PULL_U = 4.0       # the farthest a pull may move him: a tick's run past the edge, at 250 u/s and 64 ticks
CHECK = f"the killer held his spot: every cued rep logged killer_drift_u, never past {HOLD_U:g} u + one step from his spot"
PULL_CHECK = f"a pull stopped the killer at the edge: some rep pulled him (the staged one), no pull moved him over {PULL_U:g} u"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _drift(r: dict) -> object:
    return r.get("killer_drift_u", r.get("killer_off"))


def held(r: dict) -> bool:
    """The rep's killer stayed within the hold (a rep with no cue: killer_drift_u null)."""
    off = _drift(r)
    if r.get("secs") is None or (r.get("los_from_start") is False and r.get("swing_u") is None):
        return off is None
    return _num(off) and _num(r.get("hold_u")) and off <= r["hold_u"] + SLACK_U and _num(r.get("killer_pulls"))


def hold_score(reps: list[dict]) -> dict:
    """For the review: the killer's farthest step off his spot and the reps that pulled him; None before the hold."""
    rs = [r for r in reps if _num(_drift(r))]
    if not rs:
        return {"killer_drift_max": None, "killer_pulled_reps": None}
    return {"killer_drift_max": max(_drift(r) for r in rs),
            "killer_pulled_reps": sum(_num(r.get("killer_pulls")) and r["killer_pulls"] > 0 for r in rs)}


def edged(reps: list[dict]) -> bool:
    """Some held rep pulled him, and no pull of any moved him past PULL_U."""
    pulls = [r.get("pull_u") for r in reps if _num(_drift(r))]
    return all(_num(p) and p <= PULL_U for p in pulls) and any(p > 0 for p in pulls)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's hold checks over its rep rows."""
    return [(CHECK, bool(reps) and all(held(r) for r in reps)), (PULL_CHECK, edged(reps))]

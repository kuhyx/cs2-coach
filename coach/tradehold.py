"""Trade drill: the killer holds his spot through the fight (plugins/TradeDrill/TradeDrill.Hold.cs).

kuhy, 2026-12-19, Mirage spot 2/2 (Underpass, killer 951 u off): "it is literally impossible to do spot 2/2 when the
bot goes the fuck away". From bot_stop 0 the game's bot AI walked the killer 41-447 u off his spot (the session's
demo), out of sight of the hint's swing point, and 12 of 41 reps ended missed_unseen. As the peeks drill's leash
(coach.peekleash), then as the player's own (coach.tradeleash), from the cue the killer stays within HOLD_U of his spot
(review 1797711430, idea 1797711430-0: the first 48 u let him run off once hurt, "4 to 26 HP after 72 to 94 damage"; a
step past it stops him at that edge, idea 1798832249-3: back onto the spot itself was a 24 u jump of his head): each
rep row logs "hold_u", "killer_drift_u" (his farthest from the spot before a pull, null with no cue; "killer_off" in
rows before), "killer_pulls" (ticks that pulled him) and "pull_u" (the farthest one pull moved him; rows before have
none). A spot with no swing point (swing_u null) is not held, as only the AI walking into view shows him there, but
is measured like the rest (idea 1798832249-0: killer_drift_u was null on all reps of the two spots with 9 of 13
full-speed failures). A learned swing point holds it again, unless the killer's head is out of sight from that point:
"learned_blocked" true, free.
"""
from __future__ import annotations

HOLD_U = 24.0      # TradeDrill.Hold.cs HoldU
SLACK_U = 16.0     # one tick's step of a running bot past the edge before the pull
PULL_U = 4.0       # the farthest a pull may move him: a tick's run past the edge, at 250 u/s and 64 ticks
CHECK = f"every cued rep logged killer_drift_u, and a held killer never went past {HOLD_U:g} u + one step from his spot"
FREE_CHECK = f"a point with no sight of him left the killer free: some rep logged learned_blocked, past {HOLD_U:g} u, not pulled"
PULL_CHECK = f"a pull stopped the killer at the edge: some rep pulled him (the staged one), no pull moved him over {PULL_U:g} u"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _drift(r: dict) -> object:
    return r.get("killer_drift_u", r.get("killer_off"))


def free(r: dict) -> bool:
    """The rep's killer was not held: no swing point, or none that sees him."""
    return r.get("learned_blocked") is True or (r.get("los_from_start") is False and r.get("swing_u") is None)


def held(r: dict) -> bool:
    """A cued rep measured the killer, who stayed within the hold or, free, was never pulled; no cue: null."""
    off = _drift(r)
    if r.get("secs") is None:
        return off is None
    if free(r):
        return _num(off) and r.get("killer_pulls") == 0
    return _num(off) and _num(r.get("hold_u")) and off <= r["hold_u"] + SLACK_U and _num(r.get("killer_pulls"))


def hold_score(reps: list[dict]) -> dict:
    """For the review: a held killer's farthest step off his spot, a free one's, and the reps that pulled him; None
    where no rep measured it."""
    rs = [r for r in reps if _num(_drift(r))]
    return {"killer_drift_max": max((_drift(r) for r in rs if not free(r)), default=None),
            "killer_free_drift_max": max((_drift(r) for r in rs if free(r)), default=None),
            "killer_pulled_reps": sum(_num(r.get("killer_pulls")) and r["killer_pulls"] > 0 for r in rs) if rs else None}


def edged(reps: list[dict]) -> bool:
    """Some held rep pulled him, and no pull of any moved him past PULL_U."""
    pulls = [r.get("pull_u") for r in reps if _num(_drift(r))]
    return all(_num(p) and p <= PULL_U for p in pulls) and any(p > 0 for p in pulls)


def freed(reps: list[dict]) -> bool:
    """Some rep with a blocked point saw him past the hold and left him there."""
    return any(r.get("learned_blocked") is True and _num(_drift(r)) and _drift(r) > HOLD_U and r.get("killer_pulls") == 0
               for r in reps)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's hold checks over its rep rows."""
    return [(CHECK, bool(reps) and all(held(r) for r in reps)), (PULL_CHECK, edged(reps)),
            (FREE_CHECK, freed(reps))]

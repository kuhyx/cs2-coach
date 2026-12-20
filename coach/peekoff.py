"""An off-script duel counts neither way (plugins/PeekReplay/PeekReplay.Off.cs).

Review 1797710335: rows 57 and 67 (TRamp lap 2) had leashed 606 and 350; the fight was about 190 u from the spot's usual
place (its median sight_at, the place coach.strafepeek puts the bot at), 10.4 s and 6.6 s into the rep. One win counted,
one loss counted, and neither was the match duel. A duel (a result that is no timeout and no pause) that pulled the
killer back more than LEASH_TICKS times, or whose first sight is more than SIGHT_U from that median, ends OFF_SCRIPT:
no try of the spot (coach.peekpool.AWAY: out of Progress's last 3, the gate and every count), the same spot again, the
duel's own result in the row's "off_was", the distance in "sight_off". Judged in the plugin at the rep's end: it holds
the leash count and the sight, and serves the next rep right then (the coach only reads the rows). HUD: "Off script: ..."
replaces the result line's text, no line is added.
"""
from __future__ import annotations

from coach import peekpool

OFF_SCRIPT = "off_script"
LEASH_TICKS = 300   # PeekReplay.Off.cs OffLeashTicks
SIGHT_U = 150.0     # OffSightU
MIN_SIGHTS = 3      # OffMinSights: earlier sights of the spot a median needs
TOLD = "Off script"
RULE = f"a rep ended {OFF_SCRIPT} only as a duel over {LEASH_TICKS} leashed ticks or {SIGHT_U:g} u off its spot's sight, never counted"
COUNTED = f"no counted rep over {LEASH_TICKS} leashed ticks or {SIGHT_U:g} u off its spot's usual sight"
AGAIN = f"an {OFF_SCRIPT} rep that was not the last was followed by the same spot again (its lap)"
STAGED = f"the staged rep (the first duel after the stuck rep) ended {OFF_SCRIPT}"


def off(r: dict) -> bool:
    """The row's duel left the script: held back over LEASH_TICKS pulls (not in a rep he paused), or its sight over SIGHT_U off the median."""
    pulls, away = r.get("leashed"), r.get("sight_off")
    return (isinstance(pulls, int) and pulls > LEASH_TICKS and not r.get("away")) or (isinstance(away, (int, float)) and away > SIGHT_U)


def duel(r: dict) -> bool:
    """A result that is a fight: not a timeout, not a pause (away, stuck, off script)."""
    res = r.get("result")
    return isinstance(res, str) and not res.startswith("timeout") and res not in peekpool.AWAY


def _again(reps: list[dict]) -> bool:
    return all(any(n.get("spot") == r.get("spot") and n.get("lap") == r.get("lap") for n in reps[i + 1:])
               for i, r in enumerate(reps[:-1]) if r.get("result") == OFF_SCRIPT)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    held = [r for r in reps if r.get("result") == OFF_SCRIPT]
    return [(RULE, bool(reps) and all(r.get("counted") is False and off(r) and isinstance(r.get("off_was"), str) for r in held)),
            (COUNTED, bool(reps) and not any(off(r) for r in reps if duel(r) and r.get("counted"))),
            (AGAIN, bool(reps) and _again(reps)),
            (STAGED, bool(held))]

"""A first shot at the wrong enemy says so (plugins/PeekReplay/PeekReplay.AtOther.cs), [1797867216-4].

Review 1797867216: on Under A the two misses ("lost" and "spray_miss") were aimed 19-22° off the killer, at the other
enemy (first_target "other", killer_off_deg 22 and 19.4), and their first bullet offsets (over 300 u high and left)
were measured from the killer's head, so they said nothing about his aim at the man he shot. Builds on idea
1797709033580-0 (coach.peekother) and idea 1797710777-3 (coach.peekearly, coach.peekfirstoff). Now a lost or
spray_miss rep whose first shot went at the other enemy has the one result line "OTHER 19°" (killer_off_deg; without
a killer shot the spot's count) in place of the first bullet's offset, and that bullet is left out of first_avg
(coach.peekfirstoff.running). HUD budget: nothing added, the result line it replaces is the same one line.
"""
from __future__ import annotations

import math
import re

RESULTS = ("lost", "spray_miss")
CHECK = "a lost or spray_miss rep whose first shot went at the other enemy says OTHER and its degrees off the killer"
DEG = re.compile(r"OTHER (\d+)°")


def at_other(r: dict) -> bool:
    """The rep's first shot went at the other enemy, and the rep is lost or a spray_miss."""
    return r.get("first_target") == "other" and r.get("result") in RESULTS


def word(off: float) -> str:
    """Its one result line with a killer shot (PeekReplay.AtOther.cs AtOtherWord): C#'s {k:0} rounds a half up."""
    return f"OTHER {math.floor(off + 0.5)}°"


def _ok(r: dict) -> bool:
    hud, off = r.get("hud_result"), r.get("killer_off_deg")
    if not isinstance(hud, str):
        return False
    if not at_other(r):
        return DEG.fullmatch(hud) is None
    return hud == word(off) if off is not None else re.fullmatch(r"OTHER \d+/\d+", hud) is not None


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [(CHECK, bool(reps) and all(_ok(r) for r in reps))]

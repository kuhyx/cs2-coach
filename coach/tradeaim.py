"""Trade drill: "Aim toward <place>" on a spot he keeps starting off target (plugins/TradeDrill/Model.Aim.cs).

Review 1797865499: Short Stairs started about 60 degrees off on nearly every rep for six laps, Bombsite B up to 84
degrees off on lap 6, and the drill logged cue_off_deg without ever telling him. From lap AIM_LAP, a spot whose
last AIM_REPS counted reps had cue_off_deg over AIM_OFF_DEG has its wait sentence "Aim toward <killer place>" in
place of "Your mate is about to go down"; a hinted or P250 rep keeps its own line. Each rep row logs "aim" (the
place said, else null), replayed here.
"""
from __future__ import annotations

from coach import tradevoid

AIM_LAP = 2
AIM_OFF_DEG = 45.0
AIM_REPS = 2
CHECK = "the wait said where to aim from lap 2 exactly on a spot whose last 2 reps started over 45° off (aim)"


def aimed(reps: list[dict]) -> list[str | None]:
    """Each rep row's "aim" by the rule, a session's reps in order."""
    offs: dict[object, list[object]] = {}
    places: dict[object, str] = {}
    out: list[str | None] = []
    for r in reps:
        s = r.get("spot")
        last = offs.get(s, [])
        off_target = len(last) == AIM_REPS and all(isinstance(o, (int, float)) and o > AIM_OFF_DEG for o in last)
        own_line = r.get("hint") or r.get("scaffold")
        say = off_target and not own_line and r.get("lap", 1) >= AIM_LAP
        out.append(places.get(s) if say else None)
        if tradevoid.counted([r]):
            offs[s] = [r.get("cue_off_deg"), *last][:AIM_REPS]
        if r.get("killer_place"):
            places[s] = r["killer_place"]
    return out


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [(CHECK, bool(reps) and [r.get("aim", "") for r in reps] == aimed(reps))]  # "": an old plugin's row

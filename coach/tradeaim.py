"""Trade drill: the wait's "Aim toward <place>" and "Look left as you walk" (plugins/TradeDrill/Model.Aim.cs).

Review 1797865499: Short Stairs started about 60 degrees off on nearly every rep for six laps, Bombsite B up to 84
degrees off on lap 6, and the drill logged cue_off_deg without ever telling him. From lap AIM_LAP, a spot whose
last AIM_REPS counted reps had cue_off_deg over AIM_OFF_DEG has its wait sentence "Aim toward <killer place>" in
place of "Your mate is about to go down"; a hinted or P250 rep keeps its own line.

Review 1798831481: at Bombsite A he starts 8-43 degrees off, so nothing was said, and the line to the killer opened
49-60 degrees beside his view on 19 of 22 reps. From the same lap, a spot whose last AIM_REPS counted reps with a line
had the killer over LOOK_OFF_DEG to one side of his view when it opened ("saw_yaw_deg", + left) says "Look left|right
as you walk" instead, until that many in a row have him under LOOK_DONE_DEG. Each rep row logs "look" (left|right,
else null) and "aim" (the place said, else null), both replayed here.
"""
from __future__ import annotations

from coach import tradevoid
from coach.tradecue import num

AIM_LAP = 2
AIM_OFF_DEG = 45.0
AIM_REPS = 2
LOOK_OFF_DEG, LOOK_DONE_DEG = 30.0, 15.0
CHECK = ("from lap 2 the wait said where to look exactly on a spot whose last 2 reps had the killer over 30° to one side "
         "when the line opened (look), else where to aim on one whose last 2 started over 45° off (aim)")
LOOKED = "the bot playing him, looking 35° right of the killer until the line opened, was told 'Look left as you walk'"


def own_line(r: dict) -> bool:
    """The rep's wait keeps its own line (hinted, P250) or is too early for either sentence."""
    return bool(r.get("hint") or r.get("scaffold")) or r.get("lap", 1) < AIM_LAP


def looked(reps: list[dict]) -> list[str | None]:
    """Each rep row's "look" by the rule, a session's reps in order."""
    yaws: dict[object, list[float]] = {}
    side: dict[object, str | None] = {}
    out: list[str | None] = []
    for r in reps:
        s = r.get("spot")
        out.append(None if own_line(r) else side.get(s))
        yaw = r.get("saw_yaw_deg")
        if not num(yaw) or not tradevoid.counted([r]):
            continue
        last = yaws[s] = [yaw, *yaws.get(s, [])][:AIM_REPS]
        if len(last) < AIM_REPS:
            continue
        if all(y > LOOK_OFF_DEG for y in last):
            side[s] = "left"
        elif all(y < -LOOK_OFF_DEG for y in last):
            side[s] = "right"
        elif all(abs(y) < LOOK_DONE_DEG for y in last):
            side[s] = None
    return out


def aimed(reps: list[dict]) -> list[str | None]:
    """Each rep row's "aim" by the rule, a session's reps in order."""
    offs: dict[object, list[object]] = {}
    places: dict[object, str] = {}
    out: list[str | None] = []
    for r, look in zip(reps, looked(reps)):
        s = r.get("spot")
        last = offs.get(s, [])
        off_target = len(last) == AIM_REPS and all(num(o) and o > AIM_OFF_DEG for o in last)
        out.append(places.get(s) if off_target and not own_line(r) and not look else None)
        if tradevoid.counted([r]):
            offs[s] = [r.get("cue_off_deg"), *last][:AIM_REPS]
        if r.get("killer_place"):
            places[s] = r["killer_place"]
    return out


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    said = [(r.get("look", ""), r.get("aim", "")) for r in reps]  # "": an old plugin's row
    return [(CHECK, bool(reps) and said == list(zip(looked(reps), aimed(reps)))),
            (LOOKED, any(r.get("look") == "left" for r in reps))]

"""A drill's lead-in: another drill played first, as its first part (drills.json "lead_in").

kuhy, 2026-12-17: "Counter-strafe flow ... merge it together with counter-strafe taps". Start
on strafe runs the flow first, for the flow's own minutes; when it is logged, coach.practice
starts the taps for what is left of the day's minutes (the session's "then"). The flow already
logged for that plan day (or a part start, `part`): straight to the drill itself. Rule DM after
a DM that broke the rule on moving first shots: the flow again, for its AGAIN_MIN (coach.dmwarmup).
A DM session is never shorter than DM_MIN (review 1797522606: a 5-minute DM had 3.9 on the map).
A ▶ match after a match that never reached its map today: the flow first, for matchnoshow.FLOW_MIN,
then the match, its queue nudged at once (coach.matchnoshow, review 1797685834).
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date

from coach import dmwarmup, history, matchnoshow, today

DM_MIN = 10  # minutes: queue, map vote and warmup eat a short DM, too few first shots are left


def _floor(d: dict, mins: int | None) -> int | None:
    """A DM session's minutes: at least DM_MIN (the day's minutes left may be fewer; played ones pay the lock)."""
    return max(mins or d["minutes"], DM_MIN) if d["id"] == "dm" else mins


def pick(drill: Callable[[str], dict], drill_id: str, day: str | None,
         part: int | None) -> tuple[dict, int | None, str | None, list | None]:
    """(the drill to start, its minutes, its plan day ahead, then: [drill, day, minutes] after it).

    `part`: the minutes of a drill's own part after its lead-in (no lead-in again).
    """
    d = drill(drill_id)
    mins, ahead = today.slot(d["id"], day)
    shows = matchnoshow.streak(history.load(), date.today().isoformat()) if d["id"] == matchnoshow.MATCH else 0
    if part:
        if shows:  # the match after its flow: queue it now
            matchnoshow.nudge(shows)
        return d, _floor(d, part), ahead, None
    if shows:  # no-shows today: a start that lands on a map first, not a bare ▶ match
        lead, lead_min = drill(matchnoshow.FLOW), matchnoshow.FLOW_MIN
    elif not d.get("lead_in"):
        return d, _floor(d, mins), ahead, None
    else:
        lead = drill(d["lead_in"])
        lead_min = lead["minutes"]
        if _played(d["lead_in"], ahead or date.today().isoformat()):
            h, today_ = history.load(), date.today().isoformat()
            if d["id"] != "dm" or not dmwarmup.again(h, today_):
                return d, _floor(d, mins), ahead, None
            lead_min = dmwarmup.AGAIN_MIN  # the last DM broke the rule on moving first shots
            dmwarmup.tell(h, today_)  # "flow today: 2.5 % real taps (61.7 % raw): 3 more minutes of flow first"
    rest = (mins or d["minutes"]) - lead_min  # the two add up to the day's minutes left, exactly
    if rest <= 0:  # no more left than the lead-in's: the drill itself
        return d, _floor(d, mins), ahead, None
    return lead, lead_min, ahead, [d["id"], day, _floor(d, rest)]  # coach.practice: start(*then)


def _played(drill_id: str, plan_day: str) -> bool:
    from coach.gui_data import load_tracker
    return any(s.get("drill") == drill_id and (s.get("for") or s.get("date")) == plan_day and s.get("verified")
               for s in load_tracker()["sessions"])

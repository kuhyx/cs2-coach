"""A drill's lead-in: another drill played first, as its first part (drills.json "lead_in").

kuhy, 2026-12-17: "Counter-strafe flow ... merge it together with counter-strafe taps". Start
on strafe runs the flow first, for the flow's own minutes; when it is logged, coach.practice
starts the taps for what is left of the day's minutes by then (the session's "then", after()). The flow already
logged for that plan day (or a part start, `part`, or Trade won): straight to the drill itself. Rule DM has no
lead-in (kuhy, 2026-12-21: "drop this warmup"): it starts straight into Deathmatch.
A DM session is never shorter than DM_MIN (review 1797522606: a 5-minute DM had 3.9 on the map).
A ▶ match after a match that never reached its map today: the flow first, for matchnoshow.FLOW_MIN,
then the match, its queue nudged at once (coach.matchnoshow, review 1797685834).
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date

from coach import catchup, history, leadshare, matchnoshow, today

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
    # a paid day takes only what the week still wants of a missed drill (coach.catchup); a match is no drill
    slot = today.slot if part or d["id"] == matchnoshow.MATCH else catchup.slot
    mins, ahead = slot(d["id"], day)
    if slot is catchup.slot:
        catchup.note(d["id"], day)  # what the week does not ask of this day stays off it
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
        plan_day = ahead or date.today().isoformat()
        if d.get("lead_share"):  # a lead-in that is a share of the day, not a 5' warm-up (Trade, then Peeks)
            share, least = leadshare.pick(d, lead, _tracker())
            over = _begun(d["id"], plan_day) or _won(d["lead_in"], plan_day)
            lead_min = 0 if over else _share_left(d["lead_in"], plan_day, share, mins or d["minutes"], least)
        elif _played(d["lead_in"], plan_day):
            lead_min = 0
        if lead_min <= 0:
            return d, _floor(d, mins), ahead, None
    rest = (mins or d["minutes"]) - lead_min  # the two add up to the day's minutes left, exactly
    if rest <= 0:  # no more left than the lead-in's: the drill itself
        return d, _floor(d, mins), ahead, None
    return lead, lead_min, ahead, [d["id"], day, _floor(d, rest)]  # coach.practice: start(*then)


def then_after(then: list | None, lead_min: int | None, minutes: int | None) -> list | None:
    """The session's "then" once coach.blocks cut it to `minutes`: a lead-in's block that is not its
    last goes back to the pick (start the drill, no part), which gives the lead-in's next one."""
    return then[:2] if then and minutes < lead_min else then


def after(a: dict) -> list | None:
    """Session `a`'s "then" as it ends, its part at what the day lacks NOW: a lead-in done early leaves its minutes
    to the drill, not to a session of their own (kuhy, 2026-12-30, the flow done in 2 of its 5: "just continue
    the drill until I do 3 minutes")."""
    then = a.get("then")
    return [*then[:2], catchup.minutes(then[0], then[1]) or then[2]] if then and len(then) > 2 else then


def verified_min(drill_id: str, plan_day: str) -> int:
    """Active minutes of `drill_id`'s logged sessions for `plan_day`."""
    return sum((s.get("evidence") or {}).get("active_min") or 0 for s in _logged(drill_id, plan_day))


def _share_left(drill_id: str, plan_day: str, share: float, left: int, least: int) -> int:
    """Minutes still to play of a lead-in that is `share` of the day: that share of the day's
    minutes (the drill's `left` and what the lead-in played), less what it played over its blocks.
    A logged session without its minutes counts as the whole lead-in."""
    if any("active_min" not in (s.get("evidence") or {}) for s in _logged(drill_id, plan_day)):
        return 0
    done = verified_min(drill_id, plan_day)
    return max(least, round((left + done) * share)) - done


def _begun(drill_id: str, plan_day: str) -> bool:
    """He played `drill_id` itself for `plan_day`, however short: its lead-in is over, what was left of it skipped
    (kuhy, 2027-01-01, "skip" on Trade: a new start of Peeks would have brought its last minutes back)."""
    return any(r.get("drill") == drill_id and (r.get("for") or r.get("date")) == plan_day
               and (r.get("evidence") or {}).get("active_min") for r in history.load())


def _won(drill_id: str, plan_day: str) -> bool:
    """A session of `drill_id` for `plan_day` wrote its "won" row (coach.tradewon), however it ended (Finish, leaving
    its map, Abort): that block is done, and what it left unplayed is the drill's own (idea 1798831481-0)."""
    return any(r.get("drill") == drill_id and (r.get("for") or r.get("date")) == plan_day
               and any(x.get("event") == "won" for x in r.get("rows") or []) for r in history.load())


def _played(drill_id: str, plan_day: str) -> bool:
    return bool(_logged(drill_id, plan_day))


def _logged(drill_id: str, plan_day: str) -> list[dict]:
    return [s for s in _tracker()
            if s.get("drill") == drill_id and (s.get("for") or s.get("date")) == plan_day and s.get("verified")]


def _tracker() -> list[dict]:
    from coach.gui_data import load_tracker
    return load_tracker()["sessions"]

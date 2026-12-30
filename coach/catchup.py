"""The week's drills left over on days the lock asks nothing more for (its bank paid them).

kuhy, 2026-12-30: "wth is with those missed drills on tuesday and wednesday, WHY WERE THEY NOT SHOWN AS TO BE
DONE TODAY": the bank had paid both days, so today read done, while the week still wanted 54 minutes of them.
They are started today, at the minutes the week still wants. A coming day that is paid is not started at all
(kuhy, 2026-12-30: "if it is ALREADY PAID ... WHY ... am I able to click on it").
"""
from __future__ import annotations

from datetime import date, timedelta

from coach import excused, history, lockdays, today
from coach.launch import PracticeError
from coach.weekhours import week_asks


def _week(plan: dict, sessions: list[dict], day: date, now: date, owed: dict[str, int], played: dict,
          drills_left: dict[str, int]) -> tuple[dict, dict[str, int], dict[str, int]] | None:
    """`day`'s plan week: (its days filled, what the open ones ask, what the week wants of the others); None: the
    lock has no count for it."""
    rest = drills_left.get(max(now, today.week_days(plan, day)[0]).isoformat())
    if rest is None or today.week_target(plan, sessions, day) is None:
        return None
    filled = today._fill(plan, sessions, day, played)
    return filled, *week_asks({x: (m, p, x.weekday() in today.own_days(plan, x))
                               for x, (_, m, _, p) in filled.items()}, now, rest, owed)


def left(plan: dict, sessions: list[dict], now: date, owed: dict[str, int], played: dict, drills_left: dict[str, int]
         ) -> dict[str, tuple[str, int]]:
    """Day (ISO) -> (drill, minutes the week still wants of it), of the paid and the gone days in the
    plan weeks of `now` and the days ahead of it (app: missedPlan)."""
    out: dict[str, tuple[str, int]] = {}
    for day in (now, now + timedelta(days=today.AHEAD_DAYS)):
        if week := _week(plan, sessions, day, now, owed, played, drills_left):
            filled, _, gone = week
            out |= {x.isoformat(): (filled[x][0]["id"], gone[x.isoformat()]) for x in filled if gone.get(x.isoformat())}
    return out


def note(drill_id: str, day: str | None) -> None:
    """A start of `drill_id` for `day` (slot): the minutes the week does not ask of the day it plays stay off that
    day (coach.excused), however the lock's bank moves the week's rest later."""
    from coach.gui_data import load_tracker, plan
    now, owed = date.today(), lockdays.owed()
    on = date.fromisoformat(day) if day else now
    if owed is None or on < now:  # `on` < `now`: a phone's answers from an earlier day
        return
    p, sessions = plan(), load_tracker()["sessions"]
    week = _week(p, sessions, on, now, owed, history.played(), lockdays.left() or {})
    if week is None:
        return
    filled, asks, gone = week
    wants = {x: (asks | gone).get(x.isoformat(), 0) for x, (d, *_) in filled.items()
             if d["id"] == drill_id and (x <= now if on == now else x == on)}
    if wants:  # today: the earliest one missed, as slot takes it
        x = next((x for x in wants if wants[x]), max(wants))
        paid = filled[x][3]
        excused.keep(x, today.pick(p, sessions, x)[1] - paid - wants[x], paid > 0)


def slot(drill_id: str, day: str | None) -> tuple[int | None, str | None]:
    """today.slot, with what the lock calls paid: on today also the drills missed this week, at the minutes the
    week still wants; a paid day nothing else ("paid"), but the minutes the week still wants of a coming one."""
    from coach.gui_data import load_tracker, plan
    now, owed = date.today(), lockdays.owed()
    iso = day or now.isoformat()
    if owed is None:
        return today.slot(drill_id, day)
    rest = left(plan(), load_tracker()["sessions"], now, owed, history.played(), lockdays.left() or {})
    if iso == now.isoformat():
        if owed.get(iso) != 0 and today.minutes_for(drill_id):  # the day's own (or the one it asks of those missed)
            return today.slot(drill_id, day)
        for x, (drill, minutes) in sorted(rest.items()):
            if x <= iso and drill == drill_id:
                return minutes, None
    elif iso in rest and rest[iso][0] == drill_id:
        return rest[iso][1], iso
    if owed.get(iso) == 0:  # no extra drill (kuhy, 2026-12-29: "dont allow me to do extra drill that day")
        raise PracticeError("paid", f"{drill_id}: nothing left for {iso}")
    return today.slot(drill_id, day)


def minutes(drill_id: str, day: str | None) -> int:
    """What a start of `drill_id` for `day` has left to play, 0 when it is refused (coach.refill: its next block;
    kuhy, 2026-12-30: 13 of 38 minutes of a missed drill, "the drill did NOT automatically continue")."""
    try:
        return slot(drill_id, day)[0] or 0
    except PracticeError:
        return 0

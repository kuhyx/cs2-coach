"""Today's drill: the Python twin of app/lib/data/logic.dart (todayPlan, cycleInfo).

The lock (cs2-guard) asks this module what today owes, so the dashboard and the
lock always agree. Keep both in step: tests/test_today.py pins the same cases
as app/test/data/logic_test.dart.

One drill a day (kuhy, 2026-12-17: "too much context switching ... each day should be
EXACTLY ONE DRILL, and weekends should take the LONGEST DRILLS, friday/monday a bit
shorter and tuesday-thursday the shortest"). The drills take turns, one per day; a passed
gate gives its day to the next open drill. The day's length is the plan's "day_minutes"
(Mon..Sun), the same 3 tiers as the lock's quota (guard/_constants.py).

Drills ahead (kuhy, 2026-12-17: "do drills that are scheduled for future, doing them so
should grant me the time/credits in future automatically"): a session started for a later
plan day (slot) is logged with "for": that day and is done there; its minutes count on the
day he played them, and the lock banks what is over that day's quota (guard/_bank.py).

Usage: python -m coach.today [--day YYYY-MM-DD]   (prints JSON)
"""
from __future__ import annotations

import argparse
import json
from datetime import date, timedelta

from coach.rotation import rotation_index, turn  # noqa: F401  (rotation_index: re-exported)

from coach.weekhours import (  # noqa: F401  (re-exported: the gates live there for the lock)
    drill_minutes, excuse, fixed_minutes, games_h, gate_passed, gated, gates_passed, half_up, live, lock_minutes, own_days,
    passes, setting, shares, spread, week, week_asks, week_start, weekly)

AHEAD_DAYS = 6  # the app lists the plan this many days after today


def day_minutes(plan: dict, sessions: list[dict], day: date) -> int | None:
    """`day`'s minutes: the plan week's drill minutes (weekhours.drill_minutes) spread over its rotation
    days by their weekday's "day_minutes" (Mon..Sun: weekends the longest, Tue-Thu the shortest), after
    the weekly drills' own (Rule DM's 90'); hours he set mid-week change only that day on (shares).
    A week without drill hours: "day_minutes" as they are.
    None without "day_minutes"."""
    m = plan.get("day_minutes") or []
    if len(m) != 7:
        return None
    total = drill_minutes(plan, sessions, day)
    if total is None:
        return m[day.weekday()]
    days, fixed = week_days(plan, day), fixed_minutes(plan, day)
    weights = [0 if x.weekday() in own_days(plan, x) else m[x.weekday()] for x in days]
    base = drill_minutes(plan, sessions, day, mine=False)
    return shares(plan, day, weights, total - fixed, (total if base is None else base) - fixed)[days.index(day)]


def pick(plan: dict, sessions: list[dict], day: date) -> tuple[dict, int, dict[str, bool]] | None:
    """`day`'s one drill, its minutes and every live drill's gate (passed or not); None: no drill.

    A drill with its own weekday ("weekly", kuhy 2026-12-17: Rule DM "EVERY WEEK ALWAYS,
    constantly in rotation not swapped/changed") has that day, at its own minutes, gate passed
    or not; a weekly drill with no minutes of its own owns its weekday, not its length (kuhy, 2026-12-21:
    "every week will be consistent": 7 drills, one a weekday, the day's share of the week's hours);
    on the other days the drills whose gate is still open take turns. Never "off" (kept
    for history) or "warmup" (a 5-minute lead-in, not a day's drill), nor before its "from" or
    after its "until" day (ISO dates: a drill swapped in or out from tomorrow, so today's pick
    stays put). All gates passed: every drill takes turns, as maintenance.
    A day he played ahead for keeps that drill (kuhy, 2026-12-19: Saturday showed Peeks, he played
    85' of Peeks for it, then lineup drills new from Saturday moved it to Smoke lineups): the last
    session "for" `day` (slot starts one only for the drill the day shows) whose drill is a live
    rotation one, gate passed or not. Never a weekly drill's: Rule DM keeps its own day only."""
    iso, playing = day.isoformat(), live(plan, day)
    if day < date.fromisoformat(plan["start_date"]):
        return None  # before the plan: its week's days there count as done (week_target)
    fixed = {w[0]: (d, w[1]) for d in playing if (w := weekly(d, day))}
    pool = [d for d in playing if not weekly(d, day)]
    need = plan.get("pass_streak", 3)
    passed = {d["id"]: gate_passed(d, sessions, need) for d in playing}
    turns = [d for d in pool if not passed[d["id"]]] or pool
    if day.weekday() in fixed:
        d, minutes = fixed[day.weekday()]
        if minutes is None:  # its weekday only: the day's share of the week's hours
            mins = day_minutes(plan, sessions, day)
            minutes = d["minutes"] if mins is None else mins
        return d, minutes, passed
    ahead = [d for s in sessions if s.get("for") == iso for d in pool if d["id"] == s.get("drill")]
    mins = day_minutes(plan, sessions, day)
    if ahead:
        return ahead[-1], ahead[-1]["minutes"] if mins is None else mins, passed
    if not turns:
        return None
    d = turn(plan, sessions, day, turns, set(fixed))
    return d, d["minutes"] if mins is None else mins, passed


def week_days(plan: dict, day: date) -> list[date]:
    """The 7 days, Mon..Sun, of the plan week `day` falls in (weekhours.week_start)."""
    first = week_start(plan, day)
    return [first + timedelta(days=k) for k in range(7)]


def week_credit(plan: dict, sessions: list[dict], day: date) -> int:
    """The drill minutes of `day`'s plan week that count as done: the shares of its days before
    "start_date" (kuhy, 2026-12-19: "IF the plan starts IN THE MIDDLE OF WEEK, just count the remaining
    days so If I started it on ... Tuesday count monday as if it was done"). The week card adds them to
    the played count, so its target stays the week's own hours (kuhy, 2026-12-19: "why did you move this
    drill week drills cap to 6.8 hours? ... why do those caps not sum up to 10hrs in total?")."""
    start = date.fromisoformat(plan["start_date"])
    return sum(own_days(plan, x).get(x.weekday()) or day_minutes(plan, sessions, x) or 0
               for x in week_days(plan, day) if x < start)


def week_target(plan: dict, sessions: list[dict], day: date) -> int | None:
    """The drill minutes `day`'s plan week still asks of its days: drill_minutes less week_credit.
    None: the week names no drill hours."""
    total = drill_minutes(plan, sessions, day)
    return None if total is None else total - week_credit(plan, sessions, day)


def week_played(plan: dict, day: date, played: dict[str, dict[str, int]] | None) -> int:
    """The drill minutes played for `day`'s plan week, every drill but the match: the week card's count."""
    return sum(m for x in week_days(plan, day) for k, m in (played or {}).get(x.isoformat(), {}).items()
               if k != "match")


def _fill(plan: dict, sessions: list[dict], day: date,
          played: dict[str, dict[str, int]] | None) -> dict[date, tuple[dict, int, dict[str, bool], int]]:
    """The plan week's days as {day: (drill, day's minutes, gates, its minutes paid)}. Only the drill's own
    minutes in the plan week count for it (its first part's too, trade before peeks; a drill merged into it, mollies
    into flashes), its earlier days
    taking theirs first. What a drill played over its days' minutes is not lost (kuhy, 2026-12-21: 130' of
    Spray on its 90' Friday: "the extra 40 minutes ... should be moved to Saturday"): it fills what the
    days AFTER the drill's last one still miss, the earliest first, so Saturday's Peek/Trade reads
    40 + the 30 it has of its own. The same logic for any week, no day named."""
    week, out = week_days(plan, day), {}
    for x in week:
        if got := pick(plan, sessions, x):
            out[x] = [*got, 0]
    left: dict[str, int] = {}
    for x, (d, m, _, _) in out.items():
        if d["id"] not in left:
            ids = {d["id"], d.get("lead_in")} | {y["id"] for y in plan["drills"] if y.get("merged_into") == d["id"]}
            left[d["id"]] = sum(n for w in week for k, n in (played or {}).get(w.isoformat(), {}).items() if k in ids)
        out[x][3] = take = min(left[d["id"]], m)
        out[x][1] = excuse(plan, x, m, take)
        left[d["id"]] -= take
    for last, drill_id in sorted((max(x for x in out if out[x][0]["id"] == i), i) for i in left):
        for x in week:
            if x > last and x in out and left[drill_id] > 0:
                out[x][3] += (give := min(left[drill_id], out[x][1] - out[x][3]))
                left[drill_id] -= give
    return {x: (d, m, g, p) for x, (d, m, g, p) in out.items()}


def items(plan: dict, sessions: list[dict], day: date, owed: dict[str, int] | None = None,
          played: dict[str, dict[str, int]] | None = None, now: date | None = None,
          left: dict[str, int] | None = None) -> list[dict]:
    """Exactly one drill (pick). Only that drill's own minutes count for it (kuhy, 2026-12-18:
    "if I did drill A minutes for given week (no matter on what day) I should only be granted
    drill A minutes"; Saturday's Peek your lost duels read done from a Rule DM session).

    `played` (coach.history.played: plan day -> drill -> active minutes): the drill's minutes in
    the plan week, whatever day they were played for, fill its days of that week in order;
    `played` is this day's share, off its minutes: what is left is exactly the rest (kuhy: 90' Rule
    DM, 44 played: 46'; 2026-12-18: "minutes and time should ALWAYS be counted EVERYWHERE the SAME
    WAY ... use THE SAME EXACT LOGIC EVERYWHERE"). `full`: the day's minutes.
    The days from `now` (today; default `day`) to the week's end never ask more in all than the week
    still misses (week_target less week_played): its weekly drills' own days in full, then the
    rotation days, the earlier first (kuhy, 2026-12-19: "I have
    7.3/8 hr done so I am missing ... 42 minutes in total ... tomorrow play ahead shows 0 minutes").
    With the lock's own count (`left`, coach.lockdays.left) they and the drills missed add up to
    exactly that (weekhours.week_asks).
    `drilled`: nothing left to ask, not offered again (kuhy: "I see rule deathmatch as already done
    ... 90/90' done"); a session for the day short of its minutes is not ("88/90' done, so is it
    DONE or is it 88/90 with 2 minutes remaining?").
    Today's own drill played in full, the lock still wanting minutes: the earliest drill missed this week.
    `done`: the lock wants nothing more for the day (`owed`, day -> minutes, from coach.lockdays), its
    bank counted (kuhy, 2026-12-29: "daily limit shows cs2 coach done but the coach itself still shows
    30 minutes to be done"); its rest is not offered. 5 minutes played ahead for Saturday
    are not Saturday done: the lock still asks its 130. A day `owed` doesn't list: drilled.
    """
    filled = _fill(plan, sessions, day, played)
    if day not in filled:
        return []
    d, minutes, passed, paid = filled[day]
    asked, now, iso = minutes - paid, now or day, day.isoformat()
    want, target = (owed or {}).get(iso), week_target(plan, sessions, day)
    if target is not None and now <= day:
        lock = (left or {}).get(max(now, week_days(plan, day)[0]).isoformat())
        asks, gone = week_asks({x: (m, p, x.weekday() in own_days(plan, x)) for x, (_, m, _, p) in filled.items()}, now,
                               target - week_played(plan, day, played) if lock is None else lock,
                               None if lock is None else owed or {})
        asked = asks.get(iso, asked)
        if day == now and not asked and want and (x := next((x for x in filled if gone.get(x.isoformat())), None)):
            (d, minutes, passed, paid), asked = filled[x], min(gone[x.isoformat()], want)
    return [{
        "drill": d["id"], "name": d["name"], "icon": d.get("icon", ""),
        "minutes": asked, "played": paid, "full": minutes,
        "focus": not passed[d["id"]], "maintenance": passed[d["id"]],
        "done": asked == 0 if want is None else want == 0, "drilled": asked == 0, "owed": want or 0,
    }]


def today(day: date | None = None) -> dict:
    from coach import history, lockdays
    from coach.gui_data import load_tracker, plan
    day = day or date.today()
    p = plan()
    sessions, w = load_tracker()["sessions"], week(p, day)
    drills = drill_minutes(p, sessions, day)  # his hours for the week, else drills_h + the games cut
    w |= {"games_h": games_h(p, sessions, day), "drills_h": w.get("drills_h", 0) if drills is None else drills / 60,
          "credit_h": week_credit(p, sessions, day) / 60}  # the days before the plan's start: done
    return {"day": day.isoformat(), "week": w,
            "items": items(p, sessions, day, lockdays.owed(), history.played(), date.today(), lockdays.left())}


def minutes_for(drill_id: str, day: date | None = None) -> int | None:
    """Today's minutes for one drill (shorter once its gate is passed); None if not on today's list."""
    for it in today(day)["items"]:
        if it["drill"] == drill_id:
            return it["minutes"]
    return None


def next_drill(after: str) -> str | None:
    """Today's next drill not yet done (list order, after `after`), else None."""
    items = [i for i in today()["items"] if not i.get("done") and i["drill"] != after]
    return items[0]["drill"] if items else None


def slot(drill_id: str, day: str | None = None) -> tuple[int | None, str | None]:
    """(minutes, plan day) for a session of `drill_id` started for `day` (ISO; today when None).

    Today: today's minutes (None when the drill is not on today's list) and no plan day; a drill
    played in full today is refused ("drilled": a 0 fell back to its default minutes). A later
    day, up to AHEAD_DAYS on: that day's minutes; the drill must be on its list and not done.
    """
    from coach.launch import PracticeError
    now = date.today()
    if not day or day == now.isoformat():
        mins = minutes_for(drill_id)
        if mins == 0:  # kuhy, 2026-12-19: 90/90' Peeks, yet a 10' session started twice
            raise PracticeError("drilled", f"{drill_id} is played in full today")
        return mins, None
    try:
        d = date.fromisoformat(day)
    except ValueError:
        raise PracticeError("ahead", f"not a day: {day!r}") from None
    if not now < d <= now + timedelta(days=AHEAD_DAYS):
        raise PracticeError("ahead", f"{day} is not one of the next {AHEAD_DAYS} days")
    it = next((i for i in today(d)["items"] if i["drill"] == drill_id), None)
    if it is None or it["drilled"]:
        raise PracticeError("ahead", f"{drill_id} is {'done' if it else 'not planned'} on {day}")
    return it["minutes"], day


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", type=date.fromisoformat, default=None)
    print(json.dumps(today(ap.parse_args().day)))


if __name__ == "__main__":
    main()

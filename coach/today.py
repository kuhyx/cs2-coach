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

from coach.weekhours import (  # noqa: F401  (re-exported: the gates live there for the lock)
    drill_minutes, fixed_minutes, games_h, gate_passed, gated, gates_passed, half_up, live, lock_minutes, own_days,
    passes, setting, shares, spread, week, week_start, weekly)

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


def rotation_index(start: date, day: date, fixed: set[int]) -> int:
    """How many rotation days (weekdays not in `fixed`) lie between `start` and `day`."""
    days = max(0, (day - start).days)
    rest = sum((start + timedelta(days=k)).weekday() not in fixed for k in range(days % 7))
    return days // 7 * (7 - len(fixed)) + rest


def pick(plan: dict, sessions: list[dict], day: date) -> tuple[dict, int, dict[str, bool]] | None:
    """`day`'s one drill, its minutes and every live drill's gate (passed or not); None: no drill.

    A drill with its own weekday ("weekly", kuhy 2026-12-17: Rule DM "EVERY WEEK ALWAYS,
    constantly in rotation not swapped/changed") has that day, at its own minutes, gate passed
    or not; on the other days the drills whose gate is still open take turns. Never "off" (kept
    for history) or "warmup" (a 5-minute lead-in, not a day's drill), nor before its "from" or
    after its "until" day (ISO dates: a drill swapped in or out from tomorrow, so today's pick
    stays put). All gates passed: every drill takes turns, as maintenance.
    A day he played ahead for keeps that drill (kuhy, 2026-12-19: Saturday showed Peeks, he played
    85' of Peeks for it, then lineup drills new from Saturday moved it to Smoke lineups): the last
    session "for" `day` (slot starts one only for the drill the day shows) whose drill is a live
    rotation one, gate passed or not. Never a weekly drill's: Rule DM keeps its own day only."""
    iso, playing = day.isoformat(), live(plan, day)
    fixed = {w[0]: (d, w[1]) for d in playing if (w := weekly(d))}
    pool = [d for d in playing if not weekly(d)]
    need = plan.get("pass_streak", 3)
    passed = {d["id"]: gate_passed(d, sessions, need) for d in playing}
    turns = [d for d in pool if not passed[d["id"]]] or pool
    if day.weekday() in fixed:
        d, minutes = fixed[day.weekday()]
        return d, minutes, passed
    ahead = [d for s in sessions if s.get("for") == iso for d in pool if d["id"] == s.get("drill")]
    mins = day_minutes(plan, sessions, day)
    if ahead:
        return ahead[-1], ahead[-1]["minutes"] if mins is None else mins, passed
    if not turns:
        return None
    d = _turn(plan, sessions, day, turns, set(fixed))
    return d, d["minutes"] if mins is None else mins, passed


def _turn(plan: dict, sessions: list[dict], day: date, turns: list[dict], fixed: set[int]) -> dict:
    """`day`'s drill in the rotation. A day played ahead took drill X from X's own turn: that turn (the
    one nearest it, within a lap) gets the drill the day played ahead pushed out, so no drill shows
    twice in a lap and none drops out (kuhy, 2026-12-19: "why do I have Trade your mate TWICE on
    Tuesday 22 December and Wednesday 23 December?": 21' of it played ahead for Tuesday, Mollies'
    turn, and Wednesday was Trade's own)."""
    start, n = date.fromisoformat(plan["start_date"]), len(turns)
    # n a multiple of the rotation days a week: each drill would keep its weekday (and its
    # length) forever, so each lap moves on one
    def at(r: int) -> int:
        return (r + (r // n if n % (7 - len(fixed)) == 0 else 0)) % n
    ids = [t["id"] for t in turns]
    r = rotation_index(start, day, fixed)
    swaps = {}  # rotation index -> drill index it gets
    for s in sessions:
        p = date.fromisoformat(s["for"]) if s.get("for") else None
        if p is None or p.weekday() in fixed or s.get("drill") not in ids or p == day:
            continue
        rp, x = rotation_index(start, p, fixed), ids.index(s["drill"])
        near = [q for q in range(max(0, rp - n + 1), rp + n) if at(q) == x and q != rp]
        if at(rp) != x and near:
            swaps[min(near, key=lambda q: (abs(q - rp), -q))] = at(rp)
    i = swaps.get(r, at(r))
    return turns[i]


def week_days(plan: dict, day: date) -> list[date]:
    """The 7 days of the plan week `day` falls in (weeks run from "start_date")."""
    start = date.fromisoformat(plan["start_date"])
    first = start + timedelta(days=(day - start).days // 7 * 7)
    return [first + timedelta(days=k) for k in range(7)]


def items(plan: dict, sessions: list[dict], day: date, owed: dict[str, int] | None = None,
          played: dict[str, dict[str, int]] | None = None) -> list[dict]:
    """Exactly one drill (pick). Only that drill's own minutes count for it (kuhy, 2026-12-18:
    "if I did drill A minutes for given week (no matter on what day) I should only be granted
    drill A minutes"; Saturday's Peek your lost duels read done from a Rule DM session).

    `played` (coach.history.played: plan day -> drill -> active minutes): the drill's minutes in
    the plan week, whatever day they were played for, fill its days of that week in order;
    `played` is this day's share, off its minutes: what is left is exactly the rest (kuhy: 90' Rule
    DM, 44 played: 46'; 2026-12-18: "minutes and time should ALWAYS be counted EVERYWHERE the SAME
    WAY ... use THE SAME EXACT LOGIC EVERYWHERE": a floor of 5' left read 5' left after every
    session). `full`: the day's minutes. `drilled`: its minutes are all played, not
    offered again (kuhy: "I see rule deathmatch as already done ... 90/90' done"); a session
    for the day short of them is not (kuhy, 2026-12-18: "88/90' done, so is it DONE or is it
    88/90 with 2 minutes remaining?").
    `done`: drilled, and the lock wants nothing more for the day (`owed`, day -> minutes, from
    coach.lockdays; a day `owed` doesn't list counts as paid): 5 minutes played ahead for
    Saturday are not Saturday done while the lock still asks its 130.
    """
    got = pick(plan, sessions, day)
    if not got:
        return []
    d, minutes, passed = got
    iso, week = day.isoformat(), week_days(plan, day)
    pool = sum((played or {}).get(x.isoformat(), {}).get(d["id"], 0) for x in week)
    for x in week[:week.index(day)]:  # its earlier days this week take theirs first
        if (p := pick(plan, sessions, x)) and p[0]["id"] == d["id"]:
            pool -= min(pool, p[1])
    paid = min(pool, minutes)
    drilled = paid >= minutes
    left = (owed or {}).get(iso, 0)
    return [{
        "drill": d["id"], "name": d["name"], "icon": d.get("icon", ""),
        "minutes": minutes - paid, "played": paid, "full": minutes,
        "focus": not passed[d["id"]], "maintenance": passed[d["id"]],
        "done": left == 0 and drilled, "drilled": drilled, "owed": left,
    }]


def today(day: date | None = None) -> dict:
    from coach import history, lockdays
    from coach.gui_data import load_tracker, plan
    day = day or date.today()
    p = plan()
    sessions, w = load_tracker()["sessions"], week(p, day)
    drills = drill_minutes(p, sessions, day)  # his hours for the week, else drills_h + the games cut
    w |= {"games_h": games_h(p, sessions, day), "drills_h": w.get("drills_h", 0) if drills is None else drills / 60}
    return {"day": day.isoformat(), "week": w,
            "items": items(p, sessions, day, lockdays.owed(), history.played())}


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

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

AHEAD_DAYS = 6  # the app lists the plan this many days after today


def passes(d: dict, v: float) -> bool:
    return v >= d["target"] if d.get("higher") else v <= d["target"]


def gated(s: dict) -> bool:
    """Whether a logged session counts toward its gate: not one whose score says it can't reach it
    (evidence log "countable" false: a lineups session under 5 first throws, coach.nadescore)."""
    log = (s.get("evidence") or {}).get("log")
    return not (isinstance(log, dict) and log.get("countable") is False)


def gate_passed(d: dict, sessions: list[dict], need: int) -> bool:
    """`need` passing sessions in a row, at any point in the drill's history; a session that
    can't reach the gate (gated()) neither passes nor breaks the streak."""
    streak = 0
    for s in sorted((s for s in sessions if s.get("drill") == d["id"] and gated(s)), key=lambda s: s["date"]):
        streak = streak + 1 if passes(d, s["value"]) else 0
        if streak >= need:
            return True
    return False


def live(plan: dict, day: date) -> list[dict]:
    """The drills in play on `day`: never "off" or "warmup", nor before "from" or after "until"."""
    iso = day.isoformat()
    return [d for d in plan["drills"] if not d.get("off") and not d.get("warmup")
            and d.get("from", iso) <= iso <= d.get("until", iso)]


def gates_passed(plan: dict, sessions: list[dict], day: date) -> bool:
    """Every drill in play on `day` has passed its gate: until then the week asks only the plan's
    "games_h_until_gates" of games (kuhy, 2026-12-19: "are you sure we should have a total of 3hr
    of games a week? I still did not master ... all peek drills", then "60 minutes", the gates'
    percentages kept). The lock (guard/cs2_guard/_drills.py) loads this module to judge it."""
    need = plan.get("pass_streak", 3)
    return all(gate_passed(d, sessions, need) for d in live(plan, day))


def games_h(plan: dict, sessions: list[dict], day: date) -> float:
    """The game hours `day`'s plan week asks: its "games_h", at most the plan's "games_h_until_gates"
    while a drill in play has not passed its gate (kuhy, 2026-12-19: 60 minutes a week until then)."""
    h, cap = float(week(plan, day).get("games_h", 0)), plan.get("games_h_until_gates")
    return h if cap is None or gates_passed(plan, sessions, day) else min(h, float(cap))


def week(plan: dict, day: date) -> dict:
    """The plan week `day` falls in: {index, name, drills_h, games_h, review_h, started}."""
    raw = (day - date.fromisoformat(plan["start_date"])).days
    weeks = plan["cycle_weeks"]
    i = (max(0, raw) // 7) % len(weeks)
    return {"index": i, "started": raw >= 0, **weeks[i]}


def day_minutes(plan: dict, day: date) -> int | None:
    """The plan's minutes for `day`'s weekday ("day_minutes", Mon..Sun), None without them."""
    m = plan.get("day_minutes") or []
    return m[day.weekday()] if len(m) == 7 else None


def weekly(d: dict) -> tuple[int, int] | None:
    """(weekday 0=Mon, minutes) of a drill with its own day every week ("weekly"), else None."""
    w = d.get("weekly")
    return (int(w["weekday"]), int(w["minutes"])) if isinstance(w, dict) else None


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
    if ahead:
        return ahead[-1], day_minutes(plan, day) or ahead[-1]["minutes"], passed
    if not turns:
        return None
    n, r = len(turns), rotation_index(date.fromisoformat(plan["start_date"]), day, set(fixed))
    # n a multiple of the rotation days a week: each drill would keep its weekday (and its
    # length) forever, so each lap moves on one
    lap = r // n if n % (7 - len(fixed)) == 0 else 0
    d = turns[(r + lap) % n]
    return d, day_minutes(plan, day) or d["minutes"], passed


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
    games = games_h(p, sessions, day)  # the game hours cut go to drills: the lock's quota is unchanged
    w |= {"games_h": games, "drills_h": w.get("drills_h", 0) + w.get("games_h", 0) - games}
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

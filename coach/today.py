"""Today's drill list: the Python twin of app/lib/data/logic.dart (todayPlan, cycleInfo).

The lock (cs2-guard) asks this module what today owes, so the dashboard and the
lock always agree. Keep both in step: tests/test_today.py pins the same cases
as app/test/data/logic_test.dart.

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


def gate_passed(d: dict, sessions: list[dict], need: int) -> bool:
    """`need` passing sessions in a row, at any point in the drill's history."""
    streak = 0
    for s in sorted((s for s in sessions if s.get("drill") == d["id"]), key=lambda s: s["date"]):
        streak = streak + 1 if passes(d, s["value"]) else 0
        if streak >= need:
            return True
    return False


def week(plan: dict, day: date) -> dict:
    """The plan week `day` falls in: {index, name, drills_h, games_h, review_h, started}."""
    raw = (day - date.fromisoformat(plan["start_date"])).days
    weeks = plan["cycle_weeks"]
    i = (max(0, raw) // 7) % len(weeks)
    return {"index": i, "started": raw >= 0, **weeks[i]}


def items(plan: dict, sessions: list[dict], day: date) -> list[dict]:
    """Daily drills, one rotating drill, and the first drill not yet passed.

    A passed drill shrinks to a 5-minute warm-up. `done`: a verified session
    of that drill is logged for `day` (its "for" day, else the day it was played).
    """
    need = plan.get("pass_streak", 3)
    drills = [d for d in plan["drills"] if not d.get("off")]  # "off": kept for history, never planned
    passed = {d["id"]: gate_passed(d, sessions, need) for d in drills}
    # "warmup": a short daily lead-in (flow before strafe), never the drill to focus on
    focus = next((d for d in drills if not passed[d["id"]] and not d.get("warmup")), None)
    rotating = [d for d in drills if not d.get("daily")]
    offset = max(0, (day - date.fromisoformat(plan["start_date"])).days)
    rot = rotating[offset % len(rotating)] if rotating else None
    out = []
    for d in drills:
        if not (d.get("daily") or d is rot or d is focus):
            continue
        out.append({
            "drill": d["id"], "name": d["name"], "icon": d.get("icon", ""),
            "minutes": min(5, d["minutes"]) if passed[d["id"]] else d["minutes"],
            "focus": d is focus, "maintenance": passed[d["id"]],
            "done": any(s.get("drill") == d["id"] and (s.get("for") or s.get("date")) == day.isoformat()
                        and s.get("verified") for s in sessions),
        })
    return out


def today(day: date | None = None) -> dict:
    from coach.gui_data import load_tracker, plan
    day = day or date.today()
    p = plan()
    return {"day": day.isoformat(), "week": week(p, day), "items": items(p, load_tracker()["sessions"], day)}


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

    Today: today's minutes (None when the drill is not on today's list) and no plan day. A later
    day, up to AHEAD_DAYS on: that day's minutes; the drill must be on its list and not done.
    """
    from coach.launch import PracticeError
    now = date.today()
    if not day or day == now.isoformat():
        return minutes_for(drill_id), None
    try:
        d = date.fromisoformat(day)
    except ValueError:
        raise PracticeError("ahead", f"not a day: {day!r}") from None
    if not now < d <= now + timedelta(days=AHEAD_DAYS):
        raise PracticeError("ahead", f"{day} is not one of the next {AHEAD_DAYS} days")
    it = next((i for i in today(d)["items"] if i["drill"] == drill_id), None)
    if it is None or it["done"]:
        raise PracticeError("ahead", f"{drill_id} is {'done' if it else 'not planned'} on {day}")
    return it["minutes"], day


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", type=date.fromisoformat, default=None)
    print(json.dumps(today(ap.parse_args().day)))


if __name__ == "__main__":
    main()

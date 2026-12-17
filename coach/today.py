"""Today's drill list: the Python twin of app/lib/data/logic.dart (todayPlan, cycleInfo).

The lock (cs2-guard) asks this module what today owes, so the dashboard and the
lock always agree. Keep both in step: tests/test_today.py pins the same cases
as app/test/data/logic_test.dart.

Usage: python -m coach.today [--day YYYY-MM-DD]   (prints JSON)
"""
from __future__ import annotations

import argparse
import json
from datetime import date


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
    of that drill is logged for `day`.
    """
    need = plan.get("pass_streak", 3)
    passed = {d["id"]: gate_passed(d, sessions, need) for d in plan["drills"]}
    focus = next((d for d in plan["drills"] if not passed[d["id"]]), None)
    rotating = [d for d in plan["drills"] if not d.get("daily")]
    offset = max(0, (day - date.fromisoformat(plan["start_date"])).days)
    rot = rotating[offset % len(rotating)] if rotating else None
    out = []
    for d in plan["drills"]:
        if not (d.get("daily") or d is rot or d is focus):
            continue
        out.append({
            "drill": d["id"], "name": d["name"], "icon": d.get("icon", ""),
            "minutes": min(5, d["minutes"]) if passed[d["id"]] else d["minutes"],
            "focus": d is focus, "maintenance": passed[d["id"]],
            "done": any(s.get("drill") == d["id"] and s.get("date") == day.isoformat() and s.get("verified")
                        for s in sessions),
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", type=date.fromisoformat, default=None)
    print(json.dumps(today(ap.parse_args().day)))


if __name__ == "__main__":
    main()

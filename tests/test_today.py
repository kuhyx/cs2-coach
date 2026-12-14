"""coach.today must match web/src/lib/logic.ts todayPlan (the lock and the dashboard agree)."""
from __future__ import annotations

import unittest
from datetime import date

from coach.today import items, week


def drill(i: str, **o: object) -> dict:
    return {"id": i, "name": i, "minutes": 10, "daily": True, "target": 10, "higher": True} | o


PLAN = {
    "start_date": "2026-12-15", "pass_streak": 3,
    "cycle_weeks": [{"name": "Drill week"}, {"name": "Drill week"}, {"name": "Game week"}],
    "drills": [drill("a"), drill("b", minutes=15), drill("r1", daily=False), drill("r2", daily=False)],
}


def ids(day: str, sessions: list[dict] | None = None) -> list[str]:
    return [i["drill"] for i in items(PLAN, sessions or [], date.fromisoformat(day))]


class TodayTest(unittest.TestCase):
    def test_daily_plus_rotating(self) -> None:
        self.assertEqual(ids("2026-12-15"), ["a", "b", "r1"])
        self.assertEqual(ids("2026-12-16"), ["a", "b", "r2"])

    def test_passed_drill_is_a_5_minute_warmup_and_focus_moves(self) -> None:
        s = [{"drill": "a", "date": f"2026-12-1{i}", "value": 20, "verified": True} for i in range(3)]
        it = {i["drill"]: i for i in items(PLAN, s, date(2026, 12, 20))}
        self.assertEqual((it["a"]["minutes"], it["a"]["maintenance"]), (5, True))
        self.assertTrue(it["b"]["focus"])

    def test_done_needs_a_verified_session_today(self) -> None:
        s = [{"drill": "a", "date": "2026-12-15", "value": 1, "verified": True},
             {"drill": "b", "date": "2026-12-15", "value": 1}]
        done = {i["drill"]: i["done"] for i in items(PLAN, s, date(2026, 12, 15))}
        self.assertEqual(done, {"a": True, "b": False, "r1": False})

    def test_week_cycle(self) -> None:
        self.assertEqual(week(PLAN, date(2026, 12, 15))["name"], "Drill week")
        self.assertEqual(week(PLAN, date(2026, 12, 29))["name"], "Game week")
        self.assertEqual(week(PLAN, date(2027, 1, 5))["index"], 0)
        self.assertFalse(week(PLAN, date(2026, 12, 14))["started"])


if __name__ == "__main__":
    unittest.main()

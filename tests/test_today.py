"""coach.today must match app/lib/data/logic.dart todayPlan (the lock and the dashboard agree)."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest import mock

from coach import gui_data
from coach import today as T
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

    def test_a_warmup_is_planned_daily_but_never_the_focus(self) -> None:
        plan = PLAN | {"drills": [drill("w", warmup=True, minutes=5), *PLAN["drills"]]}
        it = items(plan, [], date(2026, 12, 15))
        self.assertEqual([(i["drill"], i["focus"]) for i in it][:2], [("w", False), ("a", True)])

    def test_done_needs_a_verified_session_today(self) -> None:
        s = [{"drill": "a", "date": "2026-12-15", "value": 1, "verified": True},
             {"drill": "b", "date": "2026-12-15", "value": 1}]
        done = {i["drill"]: i["done"] for i in items(PLAN, s, date(2026, 12, 15))}
        self.assertEqual(done, {"a": True, "b": False, "r1": False})

    def test_an_off_drill_is_never_planned(self) -> None:
        plan = PLAN | {"drills": [*PLAN["drills"], drill("x", daily=False, off="retired")]}
        self.assertNotIn("x", {i["drill"] for d in range(15, 22) for i in items(plan, [], date(2026, 12, d))})

    def test_week_cycle(self) -> None:
        self.assertEqual(week(PLAN, date(2026, 12, 15))["name"], "Drill week")
        self.assertEqual(week(PLAN, date(2026, 12, 29))["name"], "Game week")
        self.assertEqual(week(PLAN, date(2027, 1, 5))["index"], 0)
        self.assertFalse(week(PLAN, date(2026, 12, 14))["started"])


class TodayFromFilesTest(unittest.TestCase):
    """today()/minutes_for()/main() read drills.json and the tracker (temp copies here)."""

    def setUp(self) -> None:
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        tmp = Path(td.name)
        (tmp / "drills.json").write_text(json.dumps(PLAN))
        (tmp / "tracker.json").write_text(json.dumps({"sessions": [
            {"drill": "a", "date": f"2026-12-1{i}", "value": 20, "verified": True} for i in range(3)]}))
        for name, f in (("DRILLS", tmp / "drills.json"), ("DATA", tmp / "tracker.json")):
            p = mock.patch.object(gui_data, name, f)
            p.start()
            self.addCleanup(p.stop)

    def test_today(self) -> None:
        t = T.today(date(2026, 12, 29))
        self.assertEqual((t["day"], t["week"]["name"]), ("2026-12-29", "Game week"))
        self.assertEqual([i["drill"] for i in t["items"]], ["a", "b", "r1"])
        self.assertEqual(T.today()["day"], date.today().isoformat())

    def test_minutes_for(self) -> None:
        d = date(2026, 12, 16)
        self.assertEqual((T.minutes_for("a", d), T.minutes_for("b", d), T.minutes_for("r2", d)), (5, 15, 10))
        self.assertIsNone(T.minutes_for("r1", d))

    def test_main_prints_json(self) -> None:
        out = io.StringIO()
        with mock.patch("sys.argv", ["coach.today", "--day", "2026-12-15"]), redirect_stdout(out):
            T.main()
        self.assertEqual(json.loads(out.getvalue()), T.today(date(2026, 12, 15)))


if __name__ == "__main__":
    unittest.main()

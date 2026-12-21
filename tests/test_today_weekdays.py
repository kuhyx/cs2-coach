"""Every drill on its weekday, minutes the day's share, overflow moving forward (coach/today.py _fill)."""
from __future__ import annotations

import unittest
from datetime import date

from coach.today import items
from tests.test_today import PLAN, drill


class WeekdayScheduleTest(unittest.TestCase):
    def test_weekdays_without_minutes_and_a_start_day(self) -> None:
        # kuhy 2026-12-21: every drill on its weekday every week, minutes the day's share of the week's hours;
        # "from": the days before stay on the old turns
        ds = [drill(n, daily=False, weekly={"weekday": w, "from": "2026-12-22"}) for n, w in (("x", 1), ("y", 2))]
        plan = PLAN | {"day_minutes": [40, 40, 80, 40, 40, 80, 80], "drills": [drill("o", daily=False), *ds]}
        got = {d: [i["drill"] for i in items(plan, [], date(2026, 12, d))] for d in (22, 23, 29, 30)}
        self.assertEqual(got, {22: ["x"], 23: ["y"], 29: ["x"], 30: ["y"]})
        self.assertEqual([i["drill"] for i in items(plan, [], date(2026, 12, 21))], ["o"])
        self.assertEqual(items(plan, [], date(2026, 12, 23))[0]["full"], 2 * items(plan, [], date(2026, 12, 22))[0]["full"])

    def test_minutes_over_a_days_cap_fill_the_days_after_it(self) -> None:
        # kuhy 2026-12-21: 130' of Spray on its 90' day, "the extra 40 minutes ... moved to Saturday": the next
        # day(s) after the drill's last one, whatever their date; a merged drill's and a first part's minutes count
        plan = PLAN | {"day_minutes": [10, 10, 10, 10, 10, 10, 10], "drills": [
            drill("m", weekly={"weekday": 0}), drill("n", weekly={"weekday": 1}, lead_in="p"),
            drill("p", warmup=True), drill("q", weekly={"weekday": 2}), drill("o", until="2026-12-20", merged_into="q")]}  # o ended, its minutes are q's
        week = {"2026-12-21": {"m": 25, "p": 3}, "2026-12-22": {"o": 4}}
        got = [(i["drill"], i["played"], i["full"]) for d in range(21, 24) for i in items(plan, [], date(2026, 12, d), played=week)]
        # m: 10 and 15 over; n: its first part's 3 + 7 of them; q: o's 4 + the other 6 (2 left over, no day after)
        self.assertEqual([g[:2] for g in got], [("m", 10), ("n", 10), ("q", 10)])
        self.assertTrue(all(g[2] == got[0][2] for g in got))

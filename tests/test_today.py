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


def ids_of(plan: dict, dec_day: int) -> list[str]:
    return [i["drill"] for i in items(plan, [], date(2026, 12, dec_day))]


class TodayTest(unittest.TestCase):
    def test_exactly_one_drill_the_drills_take_turns(self) -> None:
        self.assertEqual([ids(f"2026-12-{d}") for d in range(15, 20)], [["a"], ["b"], ["r1"], ["r2"], ["a"]])

    def test_a_passed_drill_hands_its_turns_to_the_open_ones(self) -> None:
        s = [{"drill": "a", "date": f"2026-12-1{i}", "value": 20, "verified": True} for i in range(3)]
        self.assertEqual([ids(f"2026-12-{d}", s) for d in range(15, 19)], [["b"], ["r1"], ["r2"], ["b"]])
        it = items(PLAN, s, date(2026, 12, 15))[0]
        self.assertEqual((it["focus"], it["maintenance"]), (True, False))

    def test_a_session_that_cant_reach_the_gate_neither_passes_nor_breaks_it(self) -> None:
        def s(i: int, v: int, **log: object) -> dict:
            return {"drill": "a", "date": f"2026-12-1{i}", "value": v, "evidence": {"log": log}}
        short = s(1, 20, countable=False, why="under 5 first throws")
        self.assertFalse(T.gate_passed(PLAN["drills"][0], [s(0, 20), short, s(2, 20)], 3))
        self.assertTrue(T.gate_passed(PLAN["drills"][0], [s(0, 20), s(1, 0, countable=False), s(2, 20), s(3, 20)], 3))
        self.assertTrue(T.gated({"evidence": {"log": None}}) and T.gated({}) and T.gated(s(0, 1, countable=True)))

    def test_every_gate_passed_every_drill_takes_turns_as_maintenance(self) -> None:
        s = [{"drill": d, "date": f"2026-12-1{i}", "value": 20, "verified": True}
             for d in ("a", "b", "r1", "r2") for i in range(3)]
        it = items(PLAN, s, date(2026, 12, 16))
        self.assertEqual([(i["drill"], i["focus"], i["maintenance"]) for i in it], [("b", False, True)])

    def test_a_warmup_is_never_the_day(self) -> None:
        plan = PLAN | {"drills": [drill("w", warmup=True, minutes=5), *PLAN["drills"]]}
        self.assertNotIn(["w"], [ids_of(plan, d) for d in range(15, 22)])
        self.assertEqual(items(PLAN | {"drills": [drill("w", warmup=True)]}, [], date(2026, 12, 15)), [])

    def test_the_weekday_sets_the_minutes(self) -> None:
        plan = PLAN | {"day_minutes": [50, 25, 25, 25, 50, 90, 90]}  # 2026-12-15 is a Tuesday
        self.assertEqual([items(plan, [], date(2026, 12, d))[0]["minutes"] for d in range(15, 22)],
                         [25, 25, 25, 50, 90, 90, 50])
        self.assertEqual(items(PLAN | {"day_minutes": [50]}, [], date(2026, 12, 16))[0]["minutes"], 15)

    def test_seven_drills_move_on_a_day_each_lap(self) -> None:
        plan = PLAN | {"drills": [drill(f"d{i}") for i in range(7)]}
        self.assertEqual([ids_of(plan, d)[0] for d in range(15, 22)], [f"d{i}" for i in range(7)])
        self.assertEqual([ids_of(plan, d)[0] for d in range(22, 29)], [f"d{(i + 1) % 7}" for i in range(7)])

    def test_done_needs_the_days_minutes_played(self) -> None:
        # a verified session alone is not (kuhy 2026-12-18: "did I really do 90 minutes of them?")
        s = [{"drill": "b", "date": "2026-12-16", "value": 1, "verified": True}]
        self.assertTrue(items(PLAN, s, date(2026, 12, 15), played={"2026-12-15": {"a": 10}})[0]["done"])
        self.assertFalse(items(PLAN, s, date(2026, 12, 16), played={"2026-12-16": {"b": 14}})[0]["done"])

    def test_only_the_days_own_drill_does_it(self) -> None:
        # kuhy 2026-12-18: Saturday's Peek your lost duels read done from a Rule DM session for it
        plan = PLAN | {"drills": [drill("w", warmup=True), *PLAN["drills"],
                                  drill("dm", weekly={"weekday": 6, "minutes": 90})]}
        s = [{"drill": "dm", "date": "2026-12-15", "for": "2026-12-16", "value": 1, "verified": True}]
        week = {"2026-12-16": {"a": 50, "w": 50, "dm": 50}, "2026-12-17": {"w": 50}}  # dm: only played for the 16th
        self.assertEqual([(i["drill"], i["done"]) for d in (16, 17) for i in items(plan, s, date(2026, 12, d), played=week)],
                         [("b", False), ("r1", False)])
        week["2026-12-15"] = {"b": 15}
        self.assertTrue(items(plan, s, date(2026, 12, 16), played=week)[0]["done"])

    def test_a_day_played_ahead_for_keeps_its_drill(self) -> None:
        # kuhy 2026-12-19: 85' of Peeks played ahead for Saturday; drills new from Saturday moved it to
        # Smoke lineups. The last session for the day keeps its drill; a weekly day keeps its own.
        plan = PLAN | {"drills": [*PLAN["drills"], drill("dm", weekly={"weekday": 6, "minutes": 90}),
                                  drill("new", **{"from": "2026-12-19"})]}
        sat, sun = date(2026, 12, 19), date(2026, 12, 20)
        self.assertEqual(ids_of(plan, 19)[0], "new")
        s = [{"drill": "b", "date": "2026-12-17", "for": "2026-12-19", "value": 1},
             {"drill": "a", "date": "2026-12-18", "for": "2026-12-19", "value": 1},
             {"drill": "a", "date": "2026-12-18", "for": "2026-12-20", "value": 1},
             {"drill": "a", "date": "2026-12-19", "value": 1}]
        it, = items(plan, s, sat, played={"2026-12-19": {"a": 85}})
        self.assertEqual((it["drill"], it["played"], it["minutes"], it["drilled"]), ("a", 10, 0, True))
        self.assertEqual(items(plan, s, sun)[0]["drill"], "dm")
        gone = [{"drill": d, "date": "2026-12-18", "for": "2026-12-19", "value": 1} for d in ("dm", "nades")]
        self.assertEqual(items(plan, gone, sat)[0]["drill"], "new")

    def test_an_off_drill_is_never_planned(self) -> None:
        plan = PLAN | {"drills": [*PLAN["drills"], drill("x", daily=False, off="retired")]}
        self.assertNotIn("x", {i["drill"] for d in range(15, 22) for i in items(plan, [], date(2026, 12, d))})

    def test_a_weekly_drill_keeps_its_day_and_minutes(self) -> None:
        # dm every Sunday at 90 (gate passed or not); the rest take turns on the other 6 days
        plan = PLAN | {"day_minutes": [50, 25, 25, 25, 50, 90, 60],
                       "drills": [*PLAN["drills"], drill("dm", weekly={"weekday": 6, "minutes": 90})]}
        dm = [{"drill": "dm", "date": f"2026-12-1{i}", "value": 30, "verified": True} for i in range(3)]
        for d in (20, 27):
            self.assertEqual([(i["drill"], i["minutes"], i["maintenance"]) for i in items(plan, dm, date(2026, 12, d))],
                             [("dm", 90, True)])
        self.assertEqual([ids_of(plan, d)[0] for d in range(15, 29) if d not in (20, 27)],
                         ["a", "b", "r1", "r2", "a", "b", "r1", "r2", "a", "b", "r1", "r2"])
        self.assertEqual(items(plan | {"drills": [drill("dm", weekly={"weekday": 6, "minutes": 90})]}, [],
                               date(2026, 12, 21)), [])

    def test_short_sessions_for_a_day_come_off_its_minutes(self) -> None:
        # kuhy: Rule DM 90' played ahead for Sunday, 44 of them: 46' left; 88: exactly 2' left (no floor:
        # "use THE SAME EXACT LOGIC EVERYWHERE")
        plan = PLAN | {"drills": [*PLAN["drills"], drill("dm", weekly={"weekday": 6, "minutes": 90})]}
        sun = date(2026, 12, 20)
        for paid, left in ((0, 90), (44, 46), (88, 2)):
            it, = items(plan, [], sun, played={"2026-12-20": {"dm": paid, "a": 5}, "2026-12-22": {"dm": 50}})
            self.assertEqual((it["minutes"], it["played"], it["drilled"]), (left, paid, False))
        self.assertEqual(items(plan, [], sun)[0]["played"], 0)

    def test_a_drills_minutes_count_for_it_any_day_of_the_week(self) -> None:
        # kuhy 2026-12-18: "if I did drill A minutes for given week (no matter on what day) I
        # should only be granted drill A minutes": a's days this week (15 and 19, 10' each) fill
        # in order; b's minutes and next week's never count for a
        week = {"2026-12-17": {"a": 7, "b": 50}, "2026-12-20": {"a": 6}, "2026-12-21": {"a": 99}}  # Mon..Sun
        mon, fri = (items(PLAN, [], date(2026, 12, d), played=week)[0] for d in (15, 19))
        self.assertEqual([(i["drill"], i["played"], i["minutes"], i["drilled"]) for i in (mon, fri)],
                         [("a", 10, 0, True), ("a", 3, 7, False)])
        tue, = items(PLAN, [], date(2026, 12, 16), played=week)   # b's own 50, at most its 15
        self.assertEqual((tue["drill"], tue["played"], tue["drilled"]), ("b", 15, True))

    def test_a_drilled_day_is_drilled_while_the_lock_still_wants_minutes(self) -> None:
        # kuhy 2026-12-18: Rule DM played for Sunday, still offered at 46': "90/90' done"
        plan = PLAN | {"drills": [*PLAN["drills"], drill("dm", weekly={"weekday": 6, "minutes": 90})]}
        sun = date(2026, 12, 20)
        s = [{"drill": "dm", "date": "2026-12-18", "for": "2026-12-20", "value": 30, "verified": True}]
        it, = items(plan, s, sun, {"2026-12-20": 130}, {"2026-12-17": {"dm": 2}, "2026-12-20": {"dm": 88}})
        self.assertEqual((it["drilled"], it["done"], it["owed"], it["played"], it["full"]), (True, False, 130, 90, 90))
        it, = items(plan, s, sun, {"2026-12-20": 0}, {"2026-12-20": {"dm": 90}})
        self.assertEqual((it["drilled"], it["done"]), (True, True))
        self.assertFalse(items(plan, [], sun)[0]["drilled"])

    def test_a_day_the_lock_calls_paid_is_done(self) -> None:
        # kuhy 2026-12-29: "daily limit shows cs2 coach done"
        for owed, done in ({"2026-12-15": 0}, True), ({"2026-12-15": 5}, False), ({}, False):
            it, = items(PLAN, [], date(2026, 12, 15), owed)
            self.assertIs(it["done"], done)

    def test_a_session_for_the_day_short_of_its_minutes_is_not_drilled(self) -> None:
        # kuhy 2026-12-18: "88/90' done, so is it DONE or is it 88/90 with 2 minutes remaining?"
        plan = PLAN | {"drills": [*PLAN["drills"], drill("dm", weekly={"weekday": 6, "minutes": 90})]}
        s = [{"drill": "dm", "date": "2026-12-18", "for": "2026-12-20", "value": 30, "verified": True}]
        it, = items(plan, s, date(2026, 12, 20), {"2026-12-20": 0}, {"2026-12-20": {"dm": 88}})
        self.assertEqual((it["drilled"], it["done"], it["played"], it["minutes"]), (False, True, 88, 2))

    def test_as_many_drills_as_rotation_days_move_on_each_lap(self) -> None:
        plan = PLAN | {"drills": [*(drill(f"d{i}") for i in range(6)), drill("w", weekly={"weekday": 6, "minutes": 9})]}
        self.assertEqual([ids_of(plan, d)[0] for d in range(15, 22) if d != 20], ["d0", "d1", "d2", "d3", "d4", "d5"])
        self.assertEqual([ids_of(plan, d)[0] for d in range(22, 29) if d != 27], ["d1", "d2", "d3", "d4", "d5", "d0"])
        self.assertEqual(T.rotation_index(date(2026, 12, 15), date(2026, 12, 14), {6}), 0)

    def test_an_open_gate_caps_the_weeks_games(self) -> None:
        plan = PLAN | {"games_h_until_gates": 1, "cycle_weeks": [{"name": "Drill week", "games_h": 3}]}
        passed = [{"drill": d, "date": f"2026-12-1{i}", "value": 20} for d in ("a", "b", "r1", "r2") for i in range(3)]
        day = date(2026, 12, 19)
        self.assertEqual((T.gates_passed(plan, passed[:-1], day), T.games_h(plan, passed[:-1], day)), (False, 1.0))
        self.assertEqual((T.gates_passed(plan, passed, day), T.games_h(plan, passed, day)), (True, 3.0))
        self.assertEqual(T.games_h(PLAN | {"cycle_weeks": plan["cycle_weeks"]}, [], day), 3.0)  # no cap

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
        plan = PLAN | {"games_h_until_gates": 1, "cycle_weeks": [{"name": "Drill week", "drills_h": 6, "games_h": 3}]}
        (gui_data.DRILLS).write_text(json.dumps(plan))
        w = T.today(date(2026, 12, 19))["week"]
        self.assertEqual((w["drills_h"], w["games_h"], w["credit_h"]), (8, 1, 0))  # the 2 h cut go to drills
        week = {"name": "Drill week", "drills_h": 6, "games_h": 3, "review_h": 1}
        mid = plan | {"day_minutes": [50, 25, 25, 25, 50, 90, 90], "start_date": "2026-12-15", "cycle_weeks": [week]}
        (gui_data.DRILLS).write_text(json.dumps(mid))
        w = T.today(date(2026, 12, 19))["week"]  # Monday 14, before the start, is done: the target stays 8 h
        monday = T.day_minutes(mid, [], date(2026, 12, 14))
        self.assertEqual((w["drills_h"], round(w["credit_h"] * 60)), (8, monday))
        self.assertEqual(w["drills_h"] + w["games_h"] + w["review_h"], 10)  # "cap total time should ALWAYS be 10hrs"
        self.assertEqual([i["drill"] for i in t["items"]], ["r2"])  # a passed: b, r1, r2 take turns
        self.assertEqual(T.today()["day"], date.today().isoformat())

    def test_minutes_for(self) -> None:
        d = date(2026, 12, 15)
        self.assertEqual(T.minutes_for("b", d), 15)
        self.assertIsNone(T.minutes_for("a", d))

    def test_main_prints_json(self) -> None:
        out = io.StringIO()
        with mock.patch("sys.argv", ["coach.today", "--day", "2026-12-15"]), redirect_stdout(out):
            T.main()
        self.assertEqual(json.loads(out.getvalue()), T.today(date(2026, 12, 15)))


if __name__ == "__main__":
    unittest.main()

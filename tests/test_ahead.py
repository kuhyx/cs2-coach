"""Drills ahead (kuhy, 2026-12-17: "do drills that are scheduled for future, doing them so
should grant me the time/credits in future automatically"): a session started for a later
plan day is logged "for" it and is done there; the lock banks its minutes (guard/_bank.py)."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import test_practice_flow  # its fixtures; a module import, so its tests are not collected twice here
from test_today import PLAN

from coach import gui_data as G
from coach import practice as P
from coach import today as T
from coach.launch import PracticeError


class Wed(date):
    @classmethod
    def today(cls) -> date:  # type: ignore[override]
        return date(2026, 12, 16)


class SlotTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        (tmp / "drills.json").write_text(json.dumps(PLAN))
        # one drill a day, in turn: 16th b, 17th r1, 18th r2, 19th a, 20th b, 21st r1
        (tmp / "tracker.json").write_text(json.dumps({"sessions": [  # r1, played on the 16th for the 17th
            {"drill": "r1", "date": "2026-12-16", "for": "2026-12-17", "value": 1, "verified": True}]}))
        for p in (mock.patch.object(G, "DRILLS", tmp / "drills.json"), mock.patch.object(G, "DATA", tmp / "tracker.json"),
                  mock.patch.object(T, "date", Wed),  # its 10 minutes, paid for the 17th
                  mock.patch("coach.history.played", return_value={"2026-12-17": {"r1": 10}})):
            p.start()
            self.addCleanup(p.stop)

    def refused(self, drill: str, day: str) -> str:
        with self.assertRaises(PracticeError) as cm:
            T.slot(drill, day)
        return str(cm.exception.detail)

    def test_a_drill_played_in_full_today_is_refused(self) -> None:
        with mock.patch.object(T, "minutes_for", return_value=0), self.assertRaises(PracticeError) as cm:
            T.slot("b")
        self.assertEqual((cm.exception.code, cm.exception.detail), ("drilled", "b is played in full today"))

    def test_today_and_a_later_day(self) -> None:
        self.assertEqual((T.slot("b"), T.slot("r2", "2026-12-16")), ((15, None), (None, None)))
        self.assertEqual(T.slot("r2", "2026-12-18"), (10, "2026-12-18"))
        self.assertEqual(T.slot("b", "2026-12-20"), (15, "2026-12-20"))

    def test_done_on_its_plan_day_not_on_the_day_played(self) -> None:
        done = {d: {i["drill"]: i["done"] for i in T.today(date.fromisoformat(d))["items"]}["r1"]
                for d in ("2026-12-17", "2026-12-21")}
        self.assertEqual(done, {"2026-12-17": True, "2026-12-21": False})

    def test_refused(self) -> None:
        self.assertEqual(self.refused("b", "soon"), "not a day: 'soon'")
        self.assertEqual(self.refused("b", "2026-12-15"), "2026-12-15 is not one of the next 6 days")
        self.assertEqual(self.refused("b", "2026-12-23"), "2026-12-23 is not one of the next 6 days")
        self.assertEqual(self.refused("r2", "2026-12-17"), "r2 is not planned on 2026-12-17")
        self.assertEqual(self.refused("r1", "2026-12-17"), "r1 is done on 2026-12-17")
        # drilled while the lock still wants minutes: done too (kuhy 2026-12-18: "90/90' done")
        with mock.patch("coach.lockdays.owed", return_value={"2026-12-17": 130}):
            self.assertEqual(self.refused("r1", "2026-12-17"), "r1 is done on 2026-12-17")


class StartAheadTest(test_practice_flow.FlowTest):
    def test_the_session_and_its_row_carry_the_plan_day(self) -> None:
        with mock.patch.object(P.today, "slot", return_value=(10, "2026-12-18")) as slot, \
                mock.patch.object(P.history, "resume", side_effect=AssertionError("no resume ahead")):
            self.assertEqual(P.start("timings", "2026-12-18")["for"], "2026-12-18")
        slot.assert_called_once_with("timings", "2026-12-18")
        P._save_active(None)
        self.frozen("nades", score=3)
        a = P._load_active()
        P._save_active(a | {"for": "2026-12-18"})
        with mock.patch.object(P.gamelog, "save_lineups"):
            P.finish()
        self.assertEqual(G.load_tracker()["sessions"][-1]["for"], "2026-12-18")

    def test_the_app_passes_the_day(self) -> None:
        with mock.patch.object(G.practice, "start") as start:
            G.apply("start", {"drill": "dm", "day": "2026-12-18"})
        start.assert_called_once_with("dm", "2026-12-18")

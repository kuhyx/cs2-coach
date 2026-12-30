"""coach.session_end: a lineups session of only new lineups ends as logged (kuhy, 2026-12-28: 20 of 19 minutes,
73 throws at 8 smokes he had never seen, and Finish said "Too few shots to measure")."""
from __future__ import annotations

import time
import unittest
from datetime import date
from unittest import mock

import test_practice  # its fixtures; a module import, so its tests are not collected twice here

from coach import gui_data as G
from coach import nadedrill
from coach import practice as P
from coach import strafeseed, weekhours
from coach.launch import PracticeError


def throw(t: int, stage: str = "learn", landed: bool = True) -> dict:
    return {"t": t, "landed": landed, "first": True, "stage": stage, "label": f"L{t}", "dist": 10.0}


class LearningTest(unittest.TestCase):
    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        self.drill = {"id": "smokes", "name": "Smoke lineups", "minutes": 19, "score": "log", "metric": "landed_of_5",
                      "target": 5, "higher": True}
        P._save_active({"drill": "smokes", "started": time.time() - 1200, "date": date.today().isoformat(),
                        "how": "steam", "map": "de_inferno", "id": None, "mode": None, "server": "1-de_inferno",
                        "minutes": 19, "stage": "run", "block": [3, 4]})

    def finish(self, rows: list[dict]) -> dict:
        log = nadedrill.score(rows)
        ev = {"verified": True, "countable": True, "active_min": 20, "shots": 115, "ask_score": False,
              "score": log["landed_of_5"], "log": log}
        with mock.patch.object(P, "evidence", return_value=ev), mock.patch.object(P, "_drill", return_value=self.drill):
            return P.finish()

    def test_only_new_lineups_is_logged_and_leaves_the_gate_alone(self) -> None:
        self.assertEqual(self.finish([throw(t) for t in range(1, 10)])["logged"], 0)
        [s] = G.load_tracker()["sessions"]
        self.assertEqual((s["drill"], s["value"], s["verified"]), ("smokes", 0, True))
        self.assertFalse(weekhours.gated(s))  # neither a pass nor a break of the streak
        self.assertIsNone(P._load_active())

    def test_a_test_among_them_keeps_its_score(self) -> None:
        self.assertEqual(self.finish([throw(1, "aim"), throw(2)])["logged"], 1)

    def test_no_throw_at_all_has_nothing_to_log(self) -> None:
        with self.assertRaises(PracticeError) as e:
            self.finish([])
        self.assertEqual(e.exception.code, "noscore")
        self.assertIsNotNone(P._load_active())

    def test_a_block_over_with_no_scored_rep_ends_with_its_minutes(self) -> None:
        """kuhy, 2026-12-30: 3/3 minutes, 50/30 shots, all 19 reps the opening's taps: Finish said "✗ Reps" for good."""
        rows = [{"t": 1.0, "kind": "tap", "result": "shot", "stop": "late", "moving": False},
                {"t": 2.0, "event": "timeup", "reps": 0}]
        log = strafeseed.score(rows)
        self.assertEqual((log["counter_pct"], log["tap_reps"], log["ended"]), (None, 1, "timeup"))
        ev = {"verified": True, "countable": True, "active_min": 3, "shots": 50, "ask_score": False, "score": None, "log": log}
        with mock.patch.object(P, "evidence", return_value=ev), mock.patch.object(P, "_drill", return_value=self.drill):
            self.assertTrue(P._complete(P._load_active() | {"minutes": 3}, ev | {"log": log}))  # by itself, on the next tick
        self.assertIsNone(P._load_active())
        self.assertEqual(G.load_tracker()["sessions"], [])  # no drill logged, no made-up score
        row = P.history.load()[-1]
        self.assertEqual((row["why"], row["evidence"]["active_min"]), ("partial", 3))

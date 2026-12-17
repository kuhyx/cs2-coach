"""Short sessions (kuhy, 2026-12-17: "I should get those 44/72 minutes"): their measured
minutes pay the lock; Finish ends them as "partial", no drill logged, the day stays open."""
from __future__ import annotations

import json
import time
import unittest
from unittest import mock

import test_practice  # its fixtures; a module import, so its tests are not collected twice here

from coach import gui_data as G
from coach import ledger as L
from coach import practice as P


class ShortSessionTest(unittest.TestCase):
    session = test_practice.PracticeTest.session
    refused = test_practice.PracticeTest.refused

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)

    def test_too_short_ends_with_its_minutes_credited(self) -> None:  # kuhy: "I should get those 44/72 minutes"
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 4, 5)
        with mock.patch.object(P.history, "HISTORY", self.tmp / "h.jsonl"):
            out = P.finish()
            hist = P.history.load(self.tmp / "h.jsonl")
        self.assertFalse(out["evidence"]["verified"])
        self.assertLess(out["evidence"]["active_min"], out["evidence"]["need_min"])
        self.assertIsNone(out["logged"])
        self.assertEqual(out["credited"], out["evidence"]["active_min"])
        rows = json.loads(L.LEDGER.read_text())["entries"]
        self.assertEqual(sum(r["detail"]["active_min"] for r in rows), out["evidence"]["active_min"])
        self.assertTrue(all(r["detail"]["short"] for r in rows))
        self.assertEqual(G.load_tracker()["sessions"], [])  # no drill logged: the day stays open
        self.assertEqual(L.done(time.strftime("%Y-%m-%d")), set())
        self.assertEqual(hist[-1]["why"], "partial")
        self.assertIsNone(P.live())

    def test_too_few_shots_is_refused(self) -> None:
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 0.5, 5)
        e = self.refused()
        self.assertEqual(e.code, "unverified")
        self.assertFalse(e.detail["ok_shots"])
        self.assertFalse(L.LEDGER.exists())
        self.assertIsNotNone(P.live())

    def test_short_minutes_are_credited_as_they_come(self) -> None:
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 3, 5)
        P.tick()
        rows = json.loads(L.LEDGER.read_text())["entries"]
        self.assertGreater(sum(r["detail"]["active_min"] for r in rows), 0)
        self.assertIsNotNone(P.live())  # still running: he may play on to the full drill

    def test_abort_keeps_the_minutes_played(self) -> None:
        self.session("strafe", "workshop/3070244462/aim_botz", "casual", 3, 5)
        P.abort()
        self.assertGreater(sum(r["detail"]["active_min"] for r in json.loads(L.LEDGER.read_text())["entries"]), 0)
        self.assertEqual(G.load_tracker()["sessions"], [])

    def test_off_the_map_is_not_credited(self) -> None:
        self.session("strafe", "de_mirage", "casual", 3, 5)
        P.tick()
        P.abort()
        self.assertFalse(L.LEDGER.exists())


if __name__ == "__main__":
    unittest.main()

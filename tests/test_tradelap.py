"""The trade drill's laps of weak spots (review 1797609176): coach.tradelap, its rule as Model.Lap.cs."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradelap as L


def rep(spot: int, traded: bool, lap: int | None = None, stage: int = 1) -> dict:
    r = {"spot": spot, "result": "traded" if traded else "lost", "traded": traded, "stage": stage}
    return r | ({"lap": lap} if lap else {})


LAP1 = [rep(1, True, 1, 0), rep(2, False, 1, 0), rep(2, False, 1, 0), rep(2, True, 1, 0), rep(1, True, 1), rep(2, True, 1)]
LAP2 = [rep(2, True, 2), rep(2, False, 2), rep(2, True, 2), rep(2, True, 2)]
GOOD = [*LAP1, {"event": "late_kill", "lap": 1}, *LAP2, rep(1, True, 3), {"event": "timeup", "lap": 3}]


class LapTest(unittest.TestCase):
    def test_weak_spots_under_60_pct(self) -> None:
        self.assertEqual(L.weak(LAP1), {2})  # 2 of 4
        self.assertEqual(L.weak(LAP1 + LAP2), set())  # 5 of 8: none, so every spot
        self.assertEqual(L.weak(LAP1, pct=101), {1, 2})

    def test_score_per_lap(self) -> None:
        got = L.score([*LAP1[:5], rep(2, False), *LAP2[:2]])
        self.assertEqual(got, [{"lap": 1, "reps": 6, "full_reps": 2, "traded": 1, "traded_pct": 50.0},
                               {"lap": 2, "reps": 2, "full_reps": 2, "traded": 1, "traded_pct": 50.0}])
        self.assertIsNone(L.score([rep(1, True, 1, 0)])[0]["traded_pct"])  # no full-speed rep
        self.assertEqual(T.score(GOOD)["laps"][2]["traded_pct"], 100.0)

    def test_session_gives_the_lap_rule(self) -> None:
        self.assertIn("lap", T.TEST_FIELDS)

    def test_checks(self) -> None:
        self.assertTrue(all(dict(L.checks(GOOD)).values()))
        self.assertFalse(any(dict(L.checks([])).values()))
        bad = {
            L.CAME: [*LAP1, rep(1, True, 2), rep(1, True, 2), rep(1, True, 3)],  # lap 2 a spot not weak
            L.ONE: [*LAP1, rep(2, True, 2), rep(1, True, 3)],  # one trade cleared it
            L.BROKE: [*LAP1, *LAP2[:1], *LAP2[2:], rep(1, True, 3)],
            L.RUNS: [*LAP1, *LAP2, rep(2, True, 2), rep(1, True, 3)],  # played on after 2 in a row
            L.ENDED: [*LAP1, {"event": "complete", "lap": 1}],
        }
        for name, rows in bad.items():
            self.assertFalse(dict(L.checks(rows))[name], name)
        self.assertFalse(dict(L.checks([*LAP1, rep(2, True), {"event": "timeup", "lap": 1}]))[L.ENDED])  # no lap logged
        self.assertFalse(dict(L.checks([*LAP1, *LAP2[:2], rep(1, True, 3)]))[L.RUNS])  # lap 2 over, its spot not cleared


if __name__ == "__main__":
    unittest.main()

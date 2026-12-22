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


def sight(spot: int, traded: bool, lap: int = 1, los: bool | None = True, stage: int = 1) -> dict:
    return rep(spot, traded, lap, stage) | {"los_from_start": los}


# Spot 1 stands (the killer in sight from its start) and is traded 3 times, spot 2 needs a swing.
CLEAN = [sight(1, True), sight(1, True), sight(1, True), sight(2, True, los=False), sight(2, True, los=False),
         sight(2, True, los=False)]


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

    def test_a_slow_kill_leaves_the_run(self) -> None:
        slow = rep(2, True, 2) | {"slow": True}  # coach.trademaster: neither a trade in a row nor a miss
        lap2 = [rep(2, True, 2), slow, rep(2, True, 2)]
        self.assertTrue(dict(L.checks([*LAP1, *lap2, rep(1, True, 3)]))[L.RUNS])
        self.assertFalse(dict(L.checks([*LAP1, *lap2[:2], rep(1, True, 3)]))[L.RUNS])  # 1 in a row only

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

    def test_a_clean_standing_spot(self) -> None:
        self.assertEqual(L.standing([*CLEAN, sight(3, True, los=None)]), {1})
        self.assertEqual(L.clean(CLEAN), {1, 2})
        self.assertEqual(L.clean(CLEAN[1:3]), set())  # two in a row
        self.assertEqual(L.clean([*CLEAN[:3], sight(1, False)]), set())  # a miss starts the run again
        self.assertEqual(L.clean([*CLEAN[:2], sight(1, True, stage=0)]), set())  # a slowed killer's trade not counted,
        self.assertEqual(L.clean([*CLEAN[:2], sight(1, True, stage=0), sight(1, True, 2)]), {1})  # nor breaks the run

    def test_it_comes_back_every_third_lap(self) -> None:
        self.assertEqual([L.held(CLEAN, k) for k in (2, 3, 4, 5, 6)], [{1}, set(), {1}, {1}, set()])

    def test_checks_hold_a_clean_standing_spot(self) -> None:
        lap2 = [sight(2, True, 2, los=False), sight(2, True, 2, los=False)]
        lap3 = [sight(1, True, 3), sight(1, True, 3), sight(2, True, 3, los=False)]
        end = {"event": "timeup", "lap": 3}
        self.assertTrue(dict(L.checks([*CLEAN, *lap2, *lap3, end]))[L.CAME])
        both = [sight(1, True, 2), sight(1, True, 2), *lap2]
        self.assertFalse(dict(L.checks([*CLEAN, *both, *lap3, end]))[L.CAME])  # served in lap 2
        weak = [*CLEAN, *[sight(2, False, los=False)] * 3]  # spot 2 under 60 %
        parked = [sight(1, True, 2) | {"parked": True}, sight(1, True, 2), *lap2]  # parked in lap 1: never held
        self.assertTrue(dict(L.checks([*weak, *parked, *lap3, end]))[L.CAME])
        alone = [r for r in CLEAN if r["spot"] == 1]  # every spot clean: the lap holds none
        again = [sight(1, True, 2), sight(1, True, 2), sight(1, True, 3)]
        self.assertTrue(dict(L.checks([*alone, *again, end]))[L.CAME])


if __name__ == "__main__":
    unittest.main()

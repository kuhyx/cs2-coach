"""The trade drill's cap on one spot's share of a lap (review 1797609737): coach.tradepark, its rule as Model.Park.cs."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradelap as L
from coach import tradepark as P


def rep(spot: int, traded: bool, lap: int, run: int = 1, parked: bool = False) -> dict:
    return {"spot": spot, "result": "traded" if traded else "lost", "traded": traded, "stage": 1, "lap": lap,
            "run": run, "parked": parked}


# spot 2 parked after 3 reps (its block cut short at none: 3 tries), lap 2 opens with it
LAP1 = [rep(1, True, 1), rep(2, False, 1), rep(2, False, 1, 2), rep(2, False, 1, 3), rep(1, True, 1)]
GOOD = [*LAP1, rep(2, True, 2, parked=True), rep(2, True, 2), rep(2, True, 3), {"event": "timeup", "lap": 3}]


class ParkTest(unittest.TestCase):
    def test_a_spot_gets_8_reps_a_lap(self) -> None:
        self.assertEqual((P.PARK_REPS, P.TEST_PARK), (8, 3))
        self.assertIn("parked", T.TEST_FIELDS)

    def test_capped_marks_the_spots_last_rep_of_a_lap(self) -> None:
        self.assertEqual(P.capped(LAP1, 3), [False, False, False, True, False])
        self.assertEqual(P.capped([rep(1, False, 1), rep(1, False, 2)], 2), [False, False])  # a new lap counts again

    def test_checks(self) -> None:
        self.assertTrue(dict(P.checks(GOOD))[P.CHECK])
        self.assertTrue(dict(L.checks(GOOD))[L.CAME] and dict(L.checks(GOOD))[L.RUNS])
        bad = [
            [],
            LAP1,  # none came back parked
            [*LAP1, rep(2, False, 1, 1), rep(2, True, 2, parked=True)],  # a 4th rep in lap 1
            [*LAP1, rep(1, True, 2), rep(2, True, 2, parked=True)],  # lap 2 did not open with it
            [*LAP1, rep(2, True, 2, parked=True), rep(2, True, 2, parked=True)],  # not its first row back
            [rep(1, True, 1), rep(2, False, 1), rep(2, True, 2, parked=True)],  # 1 rep: not parked
        ]
        for rows in bad:
            self.assertFalse(dict(P.checks(rows))[P.CHECK], rows)

    def test_laps_take_parked_spots_first(self) -> None:
        # a parked spot opens the next lap even when it is not under 60 % (spot 1: 2 of 2), the weak one after it
        lap1 = [rep(2, False, 1), rep(1, True, 1), rep(1, True, 1)]
        rows = [*lap1, rep(1, True, 2, parked=True), rep(2, True, 2), rep(2, True, 2), rep(1, True, 2), rep(1, True, 2),
                rep(1, True, 3)]
        self.assertTrue(dict(L.checks(rows))[L.CAME])
        weak_first = [*lap1, rep(2, True, 2), rep(1, True, 2, parked=True), rep(1, True, 3)]
        self.assertFalse(dict(L.checks(weak_first))[L.CAME])  # the lap opened with the weak one, not the parked one
        # a lap 2 spot short of 2 in a row is over only if parked
        short = [*LAP1, rep(2, True, 2, parked=True), rep(2, False, 2), rep(2, True, 2, 2)]
        self.assertFalse(dict(L.checks([*short, rep(2, True, 3)]))[L.RUNS])
        self.assertTrue(dict(L.checks([*short, rep(2, True, 3, parked=True)]))[L.RUNS])

    def test_blocks_stop_at_the_cap(self) -> None:
        cut = [rep(1, False, 1), rep(1, False, 1, 2), rep(2, True, 1)]  # the 2nd miss parked spot 1
        self.assertTrue(P.blocks(cut, park=2))
        self.assertFalse(P.blocks(cut))  # under the cap the block goes on


if __name__ == "__main__":
    unittest.main()

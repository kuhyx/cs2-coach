"""coach.nadefirstbounce: the lineups self-test's first ground contact (FirstBounce.cs)."""
from __future__ import annotations

import unittest

from coach import nadebounce, nadedrill, nadetest
from coach import nadefirstbounce as F

SPOT = {"label": "CT he", "pos": [1.0, 2.0, 3.0], "ang": [-10.0, 45.0], "land": [9.0, 9.0, 9.0]}


def staged(**k: object) -> dict:
    return {"label": "CT he" + nadebounce.BOUNCE, "landed": False, "how": "burst",
            "first_bounce": [1.0, 2.0, 3.0], "first_bounce_off": -12.5} | k


class FirstBounce(unittest.TestCase):
    def test_stage_puts_the_book_first_bounce_at_his_feet(self) -> None:
        got = F.stage(SPOT)
        self.assertEqual(got["first_bounce"], [1.0, 2.0, 3.0])
        self.assertIsNot(got["first_bounce"], SPOT["pos"])
        self.assertNotIn("first_bounce", SPOT)

    def test_checks(self) -> None:
        other = {"label": "CT he", "landed": True, "how": "burst", "first_bounce": None, "first_bounce_off": None}
        stuck = {"label": "CT he" + nadebounce.BOUNCE, "landed": False, "how": "stuck", "first_bounce": None}
        ok = lambda rows: F.checks(rows)[0][1]   # noqa: E731
        self.assertTrue(ok([other, stuck, staged(), {**other, "first_bounce": [4, 5, 6], "first_bounce_off": 3.0}]))
        self.assertFalse(ok([other, stuck]))                                        # never thrown
        self.assertFalse(ok([staged(first_bounce=None)]))                           # no contact logged
        self.assertFalse(ok([staged(first_bounce=[1.0, 2.0])]))
        self.assertFalse(ok([staged(first_bounce=[1.0, 2.0, "x"])]))
        self.assertFalse(ok([staged(first_bounce_off=None)]))                       # the book's not read
        self.assertFalse(ok([staged(first_bounce_off=F.NEAR + 1)]))                 # not by his feet
        self.assertFalse(ok([staged(), {**other, "first_bounce": "here"}]))
        self.assertFalse(ok([staged(), {**stuck, "first_bounce": [1, 2, 3]}]))      # a stuck one never threw
        self.assertFalse(ok([staged(), {**stuck, "first_bounce_off": 1.0}]))
        self.assertIn(F.checks([staged()])[0], nadetest.test_checks([staged()]))   # in the self-test's checks

    def test_book_spot_passes_the_first_bounce(self) -> None:
        e = {"id": "x", "side": "CT", "nade": "hegrenade", "name": "B Window", "how": "throw",
             "pos": [0.0, 0.0, 0.0], "ang": [-10.0, 0.0], "land": [1.0, 2.0, 3.0]}
        self.assertIsNone(nadedrill.book_spot("de_dust2", e)["first_bounce"])
        self.assertEqual(nadedrill.book_spot("de_dust2", {**e, "first_bounce": [4.0, 5.0, 6.0]})["first_bounce"], [4.0, 5.0, 6.0])


if __name__ == "__main__":
    unittest.main()

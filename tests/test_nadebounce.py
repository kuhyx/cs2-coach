"""coach.nadebounce: the lineups self-test's throw at the floor, which must bounce back (Bounce.cs)."""
from __future__ import annotations

import unittest

from coach import nadebounce as B
from coach import nadetest

FIRST = {"label": "CT smoke", "ang": [-10.0, 45.0], "land": [1.0, 2.0, 3.0]}


def back(**k: object) -> dict:
    return {"label": "CT smoke" + B.BOUNCE, "landed": False, "result": "bounced", "bounce_at": [1.0, 2.0, 3.0]} | k


class Bounce(unittest.TestCase):
    def test_stage_aims_the_first_at_the_floor(self) -> None:
        got = B.stage(FIRST)
        self.assertEqual((got["label"], got["ang"], got["land"]), ("CT smoke (bounce)", [B.PITCH, 45.0], FIRST["land"]))
        self.assertEqual(FIRST["ang"], [-10.0, 45.0])   # the first untouched

    def test_checks(self) -> None:
        other = {"label": "CT smoke", "landed": True, "result": "landed"}
        stuck = {"label": "CT smoke" + B.BOUNCE, "landed": False, "result": "missed", "how": "stuck"}
        ok = lambda rows: B.checks(rows)[0][1]   # noqa: E731
        self.assertTrue(ok([other, stuck, back(), back(bounce_at=[4.0, 5.0, 6.0])]))
        self.assertFalse(ok([other, stuck]))                                   # never thrown
        self.assertFalse(ok([back(result="missed", bounce_at=None)]))           # not read as a bounce
        self.assertFalse(ok([back(bounce_at=None)]))                           # no bounce_at
        self.assertFalse(ok([back(bounce_at=[1.0, 2.0])]))
        self.assertFalse(ok([back(landed=True)]))
        self.assertFalse(ok([back(), {**other, "bounce_at": [1.0, 2.0, 3.0]}]))   # bounce_at on another result
        self.assertFalse(ok([back(), {**other, "result": "bounced", "landed": False}]))   # bounced, no bounce_at
        # in the self-test's checks
        self.assertIn(B.checks([back()])[0], nadetest.test_checks([back()]))

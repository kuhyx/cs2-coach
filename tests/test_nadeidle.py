"""coach.nadeidle: the lineups drill's seconds with no input (Idle.cs), for the review and the self-test."""
from __future__ import annotations

import unittest

from coach import nadeidle as I
from coach import nadereview, nadetest

B, R = nadetest.BOARD_S, nadetest.RESTART_S


def row(idle: object, paused: float | None = None) -> dict:
    return {"landed": True, "idle_s": idle, "paused_s": paused}


GOOD = [row(0.0, B), row(10.6, R + 0.6), row(10.6), {"event": "complete", "idle_s": 10.6}]


class Idle(unittest.TestCase):
    def test_lost_is_the_last_count(self) -> None:
        got = I.lost([row(0.0), row(12.5), {"event": "timeup", "idle_s": 165.2}, row(True), "junk", row(None)])
        self.assertEqual(got, {"idle_s": 165.2, "idle_sign": I.SIGN})
        self.assertIsNone(I.lost([row(None), {"event": "complete"}])["idle_s"])   # a plugin before Idle.cs
        self.assertIn("idle", I.SIGN)
        # in the review's throws
        self.assertEqual(nadereview.throws(GOOD)["idle_s"], 10.6)

    def test_checks(self) -> None:
        ok = lambda reps: I.checks(reps, B, R)[0][1]   # noqa: E731
        self.assertTrue(ok(GOOD))
        self.assertTrue(ok([*GOOD, {"event": "ready"}]))
        self.assertFalse(ok([]))
        self.assertFalse(ok(GOOD[:3]))                                      # no end row
        self.assertFalse(ok([*GOOD[:3], {"event": "complete"}]))            # the end row has none
        self.assertFalse(ok([*GOOD[:3], {"event": "timeup", "idle_s": 3.0}]))   # less than the rows
        self.assertFalse(ok([row(0.0, B), row(None, R + 0.6), *GOOD[2:]]))  # a row without it
        self.assertFalse(ok([row(0.0, B), row(10.6, R + 0.6), row(0.0), GOOD[3]]))   # it went back
        self.assertFalse(ok([row(0.5, B), *GOOD[1:]]))                      # the scoreboard counted as idle
        self.assertFalse(ok([row(0.0), *GOOD[1:]]))                         # no scoreboard pause
        self.assertFalse(ok([GOOD[0], row(R - 1, R + 0.6), row(R - 1), {"event": "complete", "idle_s": R - 1}]))   # short
        self.assertFalse(ok([GOOD[0], row(0.0), {"event": "complete", "idle_s": 0.0}]))   # never idle
        self.assertIn(I.checks(GOOD, B, R)[0], nadetest.test_checks(GOOD))

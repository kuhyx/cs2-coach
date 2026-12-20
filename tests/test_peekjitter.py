"""coach.peekjitter: the bot's timing varies once a spot has been won (PeekReplay.Jitter.cs)."""
from __future__ import annotations

import unittest

from coach import peekjitter, peektest
from test_peektest import LAP1, LAP2, V, rep


def failed(reps: list[dict]) -> list[str]:
    return [n for n, ok in peekjitter.checks(reps) if not ok]


class JitterTest(unittest.TestCase):
    def test_the_e2e_rows_pass(self) -> None:
        self.assertEqual(failed([*LAP1, *LAP2]), [])
        self.assertIn(peekjitter.VARIED, dict(peektest.checks([*LAP1, *LAP2])))
        self.assertNotIn(peekjitter.VARIED, dict(peektest.checks(LAP1, more_maps=True)))  # lap 1 alone may have none

    def test_no_rows_fail(self) -> None:
        self.assertEqual(failed([]), [peekjitter.LOGGED, peekjitter.VARIED])

    def test_a_spot_won_once_varies(self) -> None:
        self.assertEqual(failed([rep(1, "won", head=True), rep(1, "lost", **V)]), [])
        self.assertEqual(failed([rep(1, "won", head=True), rep(1, "lost")]), [peekjitter.VARIED])  # not varied
        self.assertEqual(failed([rep(1, "won", head=False, **V)]), [peekjitter.VARIED])  # no counted win yet
        self.assertEqual(failed([rep(1, "won", head=True), rep(2, "lost", **V)]), [peekjitter.VARIED])  # another spot's win

    def test_two_losses_in_a_row_turn_it_off_until_a_counted_win(self) -> None:
        won = rep(1, "won", head=True)
        lost = [rep(1, "lost", **V), rep(1, "spray_miss", **V)]
        self.assertEqual(failed([won, *lost, rep(1, "won", head=False), rep(1, "won", head=True), rep(1, "lost", **V)]), [])
        self.assertEqual(failed([won, *lost, rep(1, "lost", **V)]), [peekjitter.VARIED])  # still varied after two
        broken = [won, rep(1, "lost", **V), rep(1, "timeout_hit", **V), rep(1, "lost", **V)]  # not in a row
        self.assertEqual(failed(broken), [])
        self.assertEqual(failed([won, rep(1, "lost", **V), rep(1, "timeout_afk", **V), rep(1, "lost", **V), rep(1, "lost")]), [])

    def test_the_timing_fields_logged_in_range(self) -> None:
        won = rep(1, "won", head=True)
        for bad in ({"jitter_s": -0.6}, {"jitter_s": 0.9}, {"hold_s": 1.2}, {"hold_s": -0.1}, {"react_s": 0},
                    {"react_s": None}, {"varied": None}, {"hold_s": True}):
            self.assertIn(peekjitter.LOGGED, failed([won, {**rep(1, "lost", **V), **bad}]))
        for bad in ({"jitter_s": 0.2}, {"hold_s": 0.3}, {"react_s": 0}):
            self.assertIn(peekjitter.LOGGED, failed([{**won, **bad}]))
        swing = {**won, "swing": True}  # a swing rep holds him 1 s even with no variation (Swing.cs)
        self.assertIn(peekjitter.LOGGED, failed([swing]))
        self.assertNotIn(peekjitter.LOGGED, failed([{**swing, "hold_s": 1.0}]))
        del won["hold_s"]
        self.assertIn(peekjitter.LOGGED, failed([won]))

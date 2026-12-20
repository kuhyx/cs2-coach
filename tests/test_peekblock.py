"""coach.peektest.blocks: a missed spot again at once, up to 3 tries in a row (PeekReplay Model.cs Progress.Next)."""
from __future__ import annotations

import unittest

from coach import peektest
from test_peektest import LAP1, LAP2, rep

NAME = peektest.BLOCKED


def ok(reps: list[dict]) -> bool:
    return dict(peektest.blocks(reps))[NAME]


class BlockTest(unittest.TestCase):
    def test_a_miss_brings_its_spot_again_until_a_counted_win(self) -> None:
        self.assertTrue(ok([*LAP1, *LAP2]))
        self.assertTrue(ok([rep(1, "lost", run=1), rep(1, "won", head=False, run=2), rep(1, "won", head=True, run=3),
                            rep(2, "won", head=True, run=1)]))

    def test_the_third_try_moves_on(self) -> None:
        three = [rep(4, "timeout_unseen", run=1), rep(4, "lost", run=2), rep(4, "spray_miss", run=3)]
        self.assertTrue(ok([*three, rep(5, "lost", run=1), rep(5, "won", head=True, run=2)]))
        self.assertFalse(ok([*three, rep(4, "lost", run=4)]))  # a 4th try in a row
        self.assertTrue(ok([*three, rep(4, "lost", run=1), rep(4, "won", head=True, run=2)]))  # the lap's last spot: a new block

    def test_a_miss_that_parked_its_spot_ends_its_block(self) -> None:
        for park in ({"parked_reason": "reps"}, {"slump_parked": True}):  # Park.cs, Slump.cs: Next skips a parked spot
            two = [rep(1, "lost", run=1), rep(1, "lost", run=2) | park]
            self.assertTrue(ok([*two, rep(2, "lost", run=1), rep(2, "won", head=True, run=2)]))
            self.assertFalse(ok([*two, rep(1, "lost", run=3)]))  # played on while parked, as a repeat
        self.assertTrue(ok([rep(1, "lost", run=1), rep(1, "won", head=True, run=2, parked_reason=None)]))

    def test_an_away_rep_is_no_try(self) -> None:
        self.assertTrue(ok([rep(1, "lost", run=1), rep(1, "timeout_afk", run=2), rep(1, "won", head=True, run=2)]))

    def test_moving_on_after_a_miss_or_a_wrong_run_fails(self) -> None:
        self.assertFalse(ok([rep(1, "lost", run=1), rep(2, "won", head=True, run=1)]))  # left the spot
        self.assertFalse(ok([rep(1, "lost", run=1), rep(1, "won", head=True, run=1)]))  # its run not counted on
        self.assertFalse(ok([rep(1, "won", head=True, run=1), rep(2, "lost", run=2)]))  # a win starts a new block

    def test_no_repeat_seen_fails(self) -> None:
        self.assertFalse(ok([]))
        self.assertFalse(ok([rep(1, "won", head=True), rep(2, "won", head=True)]))
        self.assertFalse(ok([rep(1, "lost"), rep(1, "won", head=True)]))  # an old plugin: no run logged


if __name__ == "__main__":
    unittest.main()

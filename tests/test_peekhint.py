"""coach.peektest.hints: where the fight was (PeekReplay.Hint.cs), the rule replayed on the e2e's rows."""
from __future__ import annotations

import unittest

from coach import peekhint, peektest
from test_peektest import HINTED, LAP1, LAP2, MOVED, failed, rep

NAME = peektest.HINTED


def ok(reps: list[dict]) -> bool:
    return dict(peektest.hints(reps))[NAME]


class HintTest(unittest.TestCase):
    def test_two_losses_in_a_row_bring_two_hinted_reps(self) -> None:
        self.assertTrue(ok([rep(3, "lost"), rep(3, "spray_miss"), *[{**h, "spot": 3, "lap": 1} for h in HINTED]]))
        self.assertTrue(ok(LAP2))

    def test_a_timeout_unseen_brings_them_at_once(self) -> None:
        self.assertTrue(ok([rep(1, "timeout_unseen"), *HINTED[:1], rep(2, "won", head=True), *HINTED[1:]]))  # per spot

    def test_a_slow_or_late_sighted_timeout_brings_them_too(self) -> None:  # idea 1797684198-1 (coach.peekslow)
        self.assertTrue(ok([rep(1, "timeout_slow"), *HINTED]))
        self.assertTrue(ok([rep(1, "timeout_noshot", saw_t=11.89, secs=12.02), *HINTED]))  # the bot saw him 0.13 s before the end
        self.assertTrue(ok([rep(1, "timeout_noshot", saw_t=None, secs=12.02), *HINTED]))  # never
        self.assertFalse(ok([rep(1, "timeout_noshot", saw_t=11.0, secs=12.02), *HINTED]))  # early enough: no marks
        self.assertFalse(ok([rep(1, "timeout_noshot", saw_t=11.52, secs=12.02), *HINTED]))  # exactly 0.5 s: no marks

    def test_no_hint_seen_fails(self) -> None:
        self.assertFalse(ok([]))
        self.assertFalse(ok([rep(1, "lost"), rep(2, "lost"), rep(1, "won", head=True)]))  # not in a row on a spot
        self.assertFalse(ok([rep(1, "lost"), rep(1, "timeout_hit"), rep(1, "spray_miss"), rep(1, "won", head=True)]))  # a timeout ends the row
        self.assertFalse(ok([rep(1, "timeout_noshot"), rep(1, "timeout_missed"), rep(1, "won", head=True)]))  # timeouts are no losses

    def test_hints_where_none_were_due_or_missing_fail(self) -> None:
        self.assertFalse(ok([*LAP2[:3], LAP2[4]]))  # one loss: no hint
        self.assertFalse(ok([*LAP2[:4], {**LAP2[4], "hint": False}, LAP2[5]]))  # the first hinted rep not told
        self.assertFalse(ok([*LAP2[:6], {**LAP2[6], "hint": True}]))  # a third hinted rep

    def test_a_hinted_win_that_counted_fails(self) -> None:
        bad = [*LAP2[:4], {**HINTED[0], "counted": True}, HINTED[1], *LAP2[6:]]
        self.assertFalse(ok(bad))
        self.assertIn("only head-first or one-shot wins counted, the first shot not moving, no hint", failed([*LAP1, *bad]))

    def test_hinted_losses_in_a_row_bring_two_more(self) -> None:
        lost = rep(1, "lost", 2, hint=True)
        self.assertTrue(ok([MOVED, rep(1, "lost", 2), rep(1, "lost", 2), lost, lost, *HINTED]))
        self.assertFalse(ok([MOVED, rep(1, "lost", 2), rep(1, "lost", 2), lost, lost, rep(1, "won", 2, True)]))

    def test_the_hud_said_only_the_short_sentence(self) -> None:  # idea 1798832836-7
        said = lambda reps: dict(peektest.hints(reps))[peekhint.SHORT]
        self.assertTrue(said([rep(1, "lost"), *HINTED]))
        self.assertFalse(said([HINTED[0], {**HINTED[1], "hint_said": "Hint: green where you stood"}]))
        self.assertFalse(said([rep(1, "lost", 2, hint=True)]))  # no row says it


if __name__ == "__main__":
    unittest.main()
